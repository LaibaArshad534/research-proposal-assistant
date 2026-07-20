import os
import logging
import json as _json
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, field_validator

from backend.modules.outline import generate_outline
from backend.modules.gap_finder import find_research_gaps
from backend.modules.methodology import recommend_methodology
from backend.modules.questionnaire import generate_questionnaire
from backend.modules.evidence_table import extract_evidence_table
from backend.modules.references import (
    format_reference, search_by_title, fetch_metadata_by_doi,
    format_bibtex, FORMATTERS
)
from backend.ollama_client import OllamaError, ask_ollama
from backend.cache import get_cached, set_cached
from backend.library import add_reference, list_references, remove_reference

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("research_assistant")

app = FastAPI(title="Research Proposal Assistant")

ALLOWED_ORIGIN = os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[ALLOWED_ORIGIN],
    allow_methods=["*"],
    allow_headers=["*"],
)


class TopicRequest(BaseModel):
    topic: str

    @field_validator("topic")
    @classmethod
    def topic_must_be_reasonable(cls, v):
        v = v.strip()
        if not v:
            raise ValueError("Topic cannot be empty")
        if len(v) > 300:
            raise ValueError("Topic is too long (max 300 characters)")
        return v


class ReferenceRequest(BaseModel):
    doi: str
    style: str = "apa"


class TitleSearchRequest(BaseModel):
    query: str


class AddLibraryRequest(BaseModel):
    doi: str


@app.get("/")
def root():
    return {"status": "running"}


@app.get("/health")
def health():
    try:
        ask_ollama("ping", timeout=30)
        return {"status": "healthy", "ollama": "reachable"}
    except OllamaError as e:
        raise HTTPException(status_code=503, detail=str(e))


def _safe_call(fn, *args):
    try:
        return fn(*args)
    except OllamaError as e:
        logger.error(f"Ollama error: {e}")
        raise HTTPException(status_code=503, detail=str(e))
    except Exception:
        logger.exception("Unexpected error")
        raise HTTPException(status_code=500, detail="Something went wrong processing your request.")


def _cached_generate(module_name: str, fn, topic: str):
    cached = get_cached(module_name, topic)
    if cached is not None:
        return cached, True
    result = _safe_call(fn, topic)
    set_cached(module_name, topic, result)
    return result, False


@app.post("/generate/outline")
def outline_endpoint(req: TopicRequest):
    cached = get_cached("outline", req.topic)
    if cached is not None:
        data = _json.loads(cached)
        return {"outline": data["content"], "sources": data["sources"], "cached": True}
    result = _safe_call(generate_outline, req.topic)
    set_cached("outline", req.topic, _json.dumps(result))
    return {"outline": result["content"], "sources": result["sources"], "cached": False}


@app.post("/generate/gaps")
def gaps_endpoint(req: TopicRequest):
    cached = get_cached("gaps", req.topic)
    if cached is not None:
        data = _json.loads(cached)
        return {"gaps": data["content"], "sources": data["sources"], "cached": True}
    result = _safe_call(find_research_gaps, req.topic)
    set_cached("gaps", req.topic, _json.dumps(result))
    return {"gaps": result["content"], "sources": result["sources"], "cached": False}


@app.post("/generate/methodology")
def methodology_endpoint(req: TopicRequest):
    cached = get_cached("methodology", req.topic)
    if cached is not None:
        data = _json.loads(cached)
        return {"methodology": data["content"], "sources": data["sources"], "cached": True}
    result = _safe_call(recommend_methodology, req.topic)
    set_cached("methodology", req.topic, _json.dumps(result))
    return {"methodology": result["content"], "sources": result["sources"], "cached": False}


@app.post("/generate/questionnaire")
def questionnaire_endpoint(req: TopicRequest):
    cached = get_cached("questionnaire", req.topic)
    if cached is not None:
        data = _json.loads(cached)
        return {"questionnaire": data["content"], "sources": data["sources"], "cached": True}
    result = _safe_call(generate_questionnaire, req.topic)
    set_cached("questionnaire", req.topic, _json.dumps(result))
    return {"questionnaire": result["content"], "sources": result["sources"], "cached": False}

@app.post("/generate/reference")
def reference_endpoint(req: ReferenceRequest):
    cache_key_topic = f"{req.doi}:{req.style}"
    cached = get_cached("reference", cache_key_topic)
    if cached is not None:
        return {"reference": cached, "cached": True}
    try:
        result = format_reference(req.doi, req.style)
        set_cached("reference", cache_key_topic, result)
        return {"reference": result, "cached": False}
    except Exception as e:
        logger.error(f"Reference formatting failed: {e}")
        raise HTTPException(status_code=400, detail=f"Could not format reference: {e}")

@app.post("/generate/evidence-table")
def evidence_table_endpoint(req: TopicRequest):
    cached = get_cached("evidence_table", req.topic)
    if cached is not None:
        return {**_json.loads(cached), "cached": True}
    try:
        data = extract_evidence_table(req.topic)
    except OllamaError as e:
        logger.error(f"Ollama error: {e}")
        raise HTTPException(status_code=503, detail=str(e))
    except Exception:
        logger.exception("Unexpected error")
        raise HTTPException(status_code=500, detail="Something went wrong processing your request.")
    set_cached("evidence_table", req.topic, _json.dumps(data))
    return {**data, "cached": False}


@app.post("/references/search")
def search_references(req: TitleSearchRequest):
    try:
        results = search_by_title(req.query)
        return {"results": results}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Search failed: {e}")


@app.post("/library/add")
def library_add(req: AddLibraryRequest):
    try:
        meta = fetch_metadata_by_doi(req.doi)
        add_reference(req.doi, meta["title"], meta)
        return {"status": "added", "title": meta["title"]}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Could not add reference: {e}")


@app.get("/library")
def library_list():
    return {"references": list_references()}


@app.delete("/library/{ref_id}")
def library_remove(ref_id: int):
    remove_reference(ref_id)
    return {"status": "removed"}


@app.get("/library/bibliography")
def library_bibliography(style: str = "apa"):
    refs = list_references()
    formatter = FORMATTERS.get(style.lower())
    if not formatter:
        raise HTTPException(status_code=400, detail="Unsupported style")
    entries = sorted(formatter(r["metadata"]) for r in refs)
    return {"bibliography": entries}


@app.get("/library/export/bibtex")
def library_export_bibtex():
    refs = list_references()
    entries = [format_bibtex(r["metadata"]) for r in refs]
    return {"bibtex": "\n\n".join(entries)}