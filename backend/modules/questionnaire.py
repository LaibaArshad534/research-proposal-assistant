from backend.ollama_client import ask_ollama
from backend.retrieval.vector_store import load_or_create_index, search
from backend.retrieval.embeddings import embed_text
from backend.retrieval.sources import search_arxiv, search_openalex
from backend.retrieval.link_utils import build_source_list


def generate_questionnaire(topic: str) -> dict:
    index, metadata = load_or_create_index()
    query_emb = embed_text([topic])[0]
    local_results = search(index, metadata, query_emb, top_k=10)

    if len([r for r in local_results if r["score"] > 0.45]) < 5:
        try:
            live_papers = search_arxiv(topic, 15) + search_openalex(topic, 15)
        except Exception:
            live_papers = []
    else:
        live_papers = []

    evidence = local_results + live_papers
    evidence_text = "\n\n".join(
        f"- {p.get('title')} ({p.get('year','n/a')}): {p.get('abstract','')[:400]}"
        for p in evidence[:20]
    )

    prompt = f"""You are an academic research assistant. Using the evidence below as context,
design a research questionnaire for a study on: "{topic}"

Evidence:
{evidence_text}

Include:
1. 3-5 demographic questions relevant to this research area.
2. 8-12 Likert-scale questions (5-point: Strongly Disagree to Strongly Agree) covering the key constructs implied by the topic and evidence.
3. Brief validation suggestions (e.g. pilot testing, reliability checks like Cronbach's alpha) appropriate for this instrument.

Base the constructs on what similar studies in the evidence measured, where possible. Note explicitly if you're extrapolating beyond what the evidence directly supports."""

    content = ask_ollama(prompt)
    sources = build_source_list(evidence[:20])
    return {"content": content, "sources": sources}