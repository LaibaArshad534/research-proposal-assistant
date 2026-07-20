from backend.ollama_client import ask_ollama
from backend.retrieval.vector_store import load_or_create_index, search
from backend.retrieval.embeddings import embed_text
from backend.retrieval.sources import search_arxiv, search_openalex
from backend.retrieval.link_utils import build_source_list


def generate_outline(topic: str) -> dict:
    index, metadata = load_or_create_index()
    query_emb = embed_text([topic])[0]
    local_results = search(index, metadata, query_emb, top_k=8)

    if len([r for r in local_results if r["score"] > 0.45]) < 5:
        try:
            live_papers = search_arxiv(topic, 8) + search_openalex(topic, 8)
        except Exception:
            live_papers = []
    else:
        live_papers = []

    evidence = local_results + live_papers
    evidence_text = "\n\n".join(
        f"- {p.get('title')} ({p.get('year','n/a')}): {p.get('abstract','')[:400]}"
        for p in evidence[:12]
    )

    prompt = f"""You are an academic research assistant. Using ONLY the evidence below,
write a research proposal outline for the topic: "{topic}"

Evidence:
{evidence_text}

Structure your answer with these sections:
1. Introduction
2. Problem Statement
3. Objectives
4. Literature Review (cite the evidence above by title)
5. Methodology (high-level, to be detailed later)
6. Timeline (rough phases, no fixed dates)

Do not invent papers or facts not present in the evidence. If evidence is thin for a section, say so explicitly."""

    content = ask_ollama(prompt)
    sources = build_source_list(evidence[:12])
    return {"content": content, "sources": sources}