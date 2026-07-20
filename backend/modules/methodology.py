from backend.ollama_client import ask_ollama
from backend.retrieval.vector_store import load_or_create_index, search
from backend.retrieval.embeddings import embed_text
from backend.retrieval.sources import search_arxiv, search_openalex
from backend.retrieval.link_utils import build_source_list


def recommend_methodology(topic: str) -> dict:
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
recommend an appropriate research methodology for a study on: "{topic}"

Evidence:
{evidence_text}

Address:
1. What algorithms/models are commonly used in this area (per the evidence above)?
2. What datasets are typically used, and are any mentioned specifically in the evidence?
3. What evaluation metrics are standard for this type of work?
4. Recommend an overall experimental design, with justification tied to what similar studies did.

Do not invent methods, datasets, or metrics not supported by the evidence above. If evidence is thin on any point, say so explicitly."""

    content = ask_ollama(prompt)
    sources = build_source_list(evidence[:20])
    return {"content": content, "sources": sources}