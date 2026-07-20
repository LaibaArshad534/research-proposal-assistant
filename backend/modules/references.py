import re
import requests

CROSSREF_URL = "https://api.crossref.org/works/"


def fetch_metadata_by_doi(doi: str) -> dict:
    """Fetch clean, verified metadata for a DOI. Never invent this data."""
    r = requests.get(CROSSREF_URL + doi, timeout=15)
    r.raise_for_status()
    item = r.json()["message"]

    authors = []
    for a in item.get("author", []):
        authors.append({"given": a.get("given", ""), "family": a.get("family", "Unknown")})
    if not authors:
        authors = [{"given": "", "family": "Unknown Author"}]

    year = None
    for key in ("published-print", "published-online", "published"):
        parts = item.get(key, {}).get("date-parts", [[None]])
        if parts and parts[0][0]:
            year = parts[0][0]
            break

    return {
        "title": item.get("title", ["Untitled"])[0] if item.get("title") else "Untitled",
        "authors": authors,
        "year": year or "n.d.",
        "journal": item.get("container-title", [""])[0] if item.get("container-title") else "",
        "doi": doi,
        "volume": item.get("volume", ""),
        "issue": item.get("issue", ""),
        "pages": item.get("page", "")
    }


def search_by_title(query: str, max_results=6):
    """Search Crossref by title/keywords — no DOI needed."""
    url = "https://api.crossref.org/works"
    params = {"query.bibliographic": query, "rows": max_results}
    r = requests.get(url, params=params, timeout=15)
    r.raise_for_status()
    items = r.json()["message"]["items"]

    results = []
    for item in items:
        title = item.get("title", ["Untitled"])[0] if item.get("title") else "Untitled"
        doi = item.get("DOI", "")

        year = None
        for key in ("published-print", "published-online", "published"):
            parts = item.get(key, {}).get("date-parts", [[None]])
            if parts and parts[0][0]:
                year = parts[0][0]
                break

        authors = [a.get("family", "") for a in item.get("author", []) if a.get("family")]
        preview = ", ".join(authors[:3]) + (" et al." if len(authors) > 3 else "")

        results.append({
            "doi": doi,
            "title": title,
            "year": year or "n.d.",
            "authors_preview": preview or "Unknown author"
        })
    return results


def format_apa(meta: dict) -> str:
    authors = ", ".join(
        f"{a['family']}, {a['given'][0]}." if a['given'] else a['family']
        for a in meta["authors"]
    )
    return f"{authors} ({meta['year']}). {meta['title']}. {meta['journal']}, {meta['volume']}({meta['issue']}), {meta['pages']}. https://doi.org/{meta['doi']}"


def format_ieee(meta: dict, index: int = 1) -> str:
    authors = ", ".join(
        f"{a['given'][0]}. {a['family']}" if a['given'] else a['family']
        for a in meta["authors"]
    )
    return f"[{index}] {authors}, \"{meta['title']},\" {meta['journal']}, vol. {meta['volume']}, no. {meta['issue']}, pp. {meta['pages']}, {meta['year']}."


def format_mla(meta: dict) -> str:
    authors = ", ".join(
        f"{a['family']}, {a['given']}" if a['given'] else a['family']
        for a in meta["authors"]
    )
    return f"{authors}. \"{meta['title']}.\" {meta['journal']}, vol. {meta['volume']}, no. {meta['issue']}, {meta['year']}, pp. {meta['pages']}."


def format_bibtex(meta: dict) -> str:
    first_author = meta["authors"][0]["family"] if meta["authors"] else "unknown"
    key = re.sub(r'[^a-zA-Z0-9]', '', first_author) + str(meta["year"])
    authors = " and ".join(
        f"{a['family']}, {a['given']}" if a['given'] else a['family']
        for a in meta["authors"]
    )
    return f"""@article{{{key},
  author  = {{{authors}}},
  title   = {{{meta['title']}}},
  journal = {{{meta['journal']}}},
  year    = {{{meta['year']}}},
  volume  = {{{meta['volume']}}},
  number  = {{{meta['issue']}}},
  pages   = {{{meta['pages']}}},
  doi     = {{{meta['doi']}}}
}}"""


FORMATTERS = {
    "apa": format_apa,
    "ieee": format_ieee,
    "mla": format_mla
}


def format_reference(doi: str, style: str = "apa") -> str:
    meta = fetch_metadata_by_doi(doi)
    formatter = FORMATTERS.get(style.lower())
    if not formatter:
        raise ValueError(f"Unsupported style: {style}. Choose from {list(FORMATTERS.keys())}")
    return formatter(meta)