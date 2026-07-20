import requests
import feedparser


def search_arxiv(query: str, max_results=10, timeout=15):
    url = "http://export.arxiv.org/api/query"
    params = {"search_query": f"all:{query}", "max_results": max_results}
    try:
        r = requests.get(url, params=params, timeout=timeout)
        r.raise_for_status()
    except requests.exceptions.RequestException:
        return []

    feed = feedparser.parse(r.text)
    results = []
    for entry in feed.entries:
        results.append({
            "title": entry.title,
            "abstract": entry.summary,
            "authors": [a.name for a in entry.authors],
            "year": entry.published[:4],
            "url": entry.link,
            "source": "arxiv"
        })
    return results


def search_openalex(query: str, max_results=10, timeout=15):
    url = "https://api.openalex.org/works"
    params = {"search": query, "per-page": max_results}
    try:
        r = requests.get(url, params=params, timeout=timeout)
        r.raise_for_status()
    except requests.exceptions.RequestException:
        return []

    results = []
    for w in r.json().get("results", []):
        results.append({
            "title": w.get("title"),
            "abstract": reconstruct_abstract(w.get("abstract_inverted_index")),
            "doi": w.get("doi"),
            "year": w.get("publication_year"),
            "source": "openalex"
        })
    return results


def reconstruct_abstract(inverted_index):
    if not inverted_index:
        return ""
    positions = {}
    for word, idxs in inverted_index.items():
        for i in idxs:
            positions[i] = word
    return " ".join(positions[i] for i in sorted(positions))