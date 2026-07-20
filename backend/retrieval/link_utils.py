def build_source_list(evidence: list[dict]) -> list[dict]:
    """Turns retrieved evidence into a clean, deduplicated list of real sources with links."""
    seen_titles = set()
    sources = []
    for p in evidence:
        title = p.get("title", "Untitled")
        if not title or title in seen_titles:
            continue
        seen_titles.add(title)

        link = None
        if p.get("url"):
            link = p["url"]
        elif p.get("doi"):
            link = f"https://doi.org/{p['doi']}"

        sources.append({
            "title": title,
            "year": p.get("year", "n/a"),
            "link": link
        })
    return sources