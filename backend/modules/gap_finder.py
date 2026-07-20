from backend.ollama_client import ask_ollama
from backend.retrieval.vector_store import load_or_create_index, search
from backend.retrieval.embeddings import embed_text
from backend.retrieval.sources import search_arxiv, search_openalex
from backend.retrieval.link_utils import build_source_list


def find_research_gaps(topic: str) -> dict:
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

    prompt = f"""You are an academic research assistant. Using ONLY the evidence below,
identify research gaps in the field of: "{topic}"

Evidence:
{evidence_text}

For each gap you identify:
1. State the gap clearly.
2. Explain what's missing or unresolved, citing which paper(s) above point to it (by title).
3. Rank gaps by how significant/actionable they appear to be.

Do not invent papers or gaps not supported by the evidence above. If evidence is thin, say so explicitly."""

    content = ask_ollama(prompt)
    sources = build_source_list(evidence[:20])
    return {"content": content, "sources": sources}