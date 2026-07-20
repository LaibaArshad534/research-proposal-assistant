import json
import re
import logging
from backend.ollama_client import ask_ollama
from backend.retrieval.vector_store import load_or_create_index, search
from backend.retrieval.embeddings import embed_text
from backend.retrieval.sources import search_arxiv, search_openalex

logger = logging.getLogger("research_assistant")


def _extract_valid_objects(raw: str) -> list[dict]:
    """
    Robust fallback parser: if the full array doesn't parse, pull out
    individual {...} objects and keep only the ones that parse correctly.
    """
    objects = []
    depth = 0
    start = None
    for i, ch in enumerate(raw):
        if ch == '{':
            if depth == 0:
                start = i
            depth += 1
        elif ch == '}':
            depth -= 1
            if depth == 0 and start is not None:
                candidate = raw[start:i + 1]
                try:
                    obj = json.loads(candidate)
                    if isinstance(obj, dict) and "title" in obj:
                        objects.append(obj)
                except json.JSONDecodeError:
                    pass
                start = None
    return objects


def extract_evidence_table(topic: str) -> dict:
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

    evidence = [p for p in (local_results + live_papers) if p.get("abstract")][:6]

    if not evidence:
        return {"table": [], "consensus": None, "counts": None}

    papers_text = "\n\n".join(
        f"Paper {i+1}: {p.get('title', 'Untitled')} ({p.get('year', 'n/a')})\nAbstract: {p.get('abstract', '')[:300]}"
        for i, p in enumerate(evidence)
    )

    prompt = f"""Extract structured data from these paper abstracts as a JSON array. Topic: "{topic}"

{papers_text}

For each paper, output an object with these exact keys: title, year, method_or_approach, dataset_or_population, sample_size, key_finding, stance.

stance must be exactly one of: "Supports", "Contradicts", "Neutral" — relative to whether the paper's finding supports approaches to "{topic}".

Output ONLY the JSON array. No explanation, no markdown fences, no text before or after. Keep each key_finding under 20 words to avoid truncation. Example of one object:
{{"title": "Example Paper", "year": "2021", "method_or_approach": "CNN", "dataset_or_population": "fundus images", "sample_size": "Not reported", "key_finding": "Improved detection accuracy.", "stance": "Supports"}}"""

    raw = ask_ollama(prompt, timeout=200)

    match = re.search(r'\[.*\]', raw, re.DOTALL)
    json_text = match.group(0) if match else raw

    table = None
    try:
        parsed = json.loads(json_text)
        if isinstance(parsed, list) and len(parsed) > 0:
            table = parsed
    except json.JSONDecodeError:
        pass

    if table is None:
        logger.warning(f"Evidence table: full JSON parse failed, attempting object-level recovery. Raw output: {raw[:500]}")
        recovered = _extract_valid_objects(raw)
        if recovered:
            table = recovered
        else:
            logger.error(f"Evidence table: could not recover any valid objects. Full raw output: {raw}")
            table = [{
                "title": p.get("title", "Untitled"),
                "year": p.get("year", "n/a"),
                "method_or_approach": "Could not extract",
                "dataset_or_population": "-",
                "sample_size": "-",
                "key_finding": "The model's output could not be parsed as structured data for this paper.",
                "stance": "Neutral"
            } for p in evidence]

    title_to_link = {}
    for p in evidence:
        t = p.get("title", "")
        if p.get("url"):
            title_to_link[t] = p["url"]
        elif p.get("doi"):
            doi = p["doi"]
            title_to_link[t] = doi if doi.startswith("http") else f"https://doi.org/{doi}"

    for row in table:
        row.setdefault("title", "Untitled")
        row.setdefault("year", "n/a")
        row.setdefault("method_or_approach", "Not reported")
        row.setdefault("dataset_or_population", "Not reported")
        row.setdefault("sample_size", "Not reported")
        row.setdefault("key_finding", "Not reported")

        row_title = row.get("title", "")
        link = title_to_link.get(row_title)
        if not link:
            for orig_title, orig_link in title_to_link.items():
                if row_title[:40].lower() in orig_title.lower() or orig_title[:40].lower() in row_title.lower():
                    link = orig_link
                    break
        row["link"] = link or None
        if row.get("stance") not in ("Supports", "Contradicts", "Neutral"):
            row["stance"] = "Neutral"

    supports = sum(1 for r in table if r["stance"] == "Supports")
    contradicts = sum(1 for r in table if r["stance"] == "Contradicts")
    neutral = sum(1 for r in table if r["stance"] == "Neutral")
    total = len(table)

    if total == 0:
        consensus = None
    elif contradicts == 0 and supports > 0:
        consensus = f"Strong agreement — {supports} of {total} papers support this direction, none contradict."
    elif supports > contradicts * 2 and supports > 0:
        consensus = f"Mostly supportive — {supports} support, {contradicts} contradict, {neutral} neutral."
    elif contradicts > supports:
        consensus = f"Mixed to critical — {contradicts} papers raise contradictions or limitations vs {supports} supporting, {neutral} neutral."
    elif supports == 0 and contradicts == 0:
        consensus = f"No clear stance found — all {neutral} papers were neutral, inconclusive, or the topic wasn't directly evaluated for support/contradiction."
    else:
        consensus = f"Mixed evidence — {supports} support, {contradicts} contradict, {neutral} neutral. No strong consensus."

    return {"table": table, "consensus": consensus, "counts": {"supports": supports, "contradicts": contradicts, "neutral": neutral}}