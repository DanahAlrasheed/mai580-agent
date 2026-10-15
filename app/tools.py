import json
from pathlib import Path
from langchain_core.tools import tool

CATALOGUE = json.loads(
    (Path(__file__).resolve().parent.parent / "data" / "catalogue.json").read_text(encoding="utf-8"))


@tool
def search_papers(topic: str) -> list[dict]:
    """Search the local paper catalogue by topic keyword (e.g. 'rag', 'agents', 'reasoning').
    Returns matching papers with title, first author, year and arXiv ID."""
    t = topic.lower()
    return [
        {k: p[k] for k in ("title", "first_author", "year", "arxiv_id")}
        for p in CATALOGUE.values()
        if t in p["title"].lower() or any(t in x or x in t for x in p["topics"])
    ]


@tool
def get_paper(arxiv_id: str) -> dict:
    """Look up one paper by arXiv ID (e.g. '2210.03629'): title, first author, year, topics, summary.
    Returns an error dict if the ID is not in the catalogue."""
    return CATALOGUE.get(arxiv_id.replace("arXiv:", "").strip(), {"error": f"No paper {arxiv_id}"})


@tool
def check_citation(title: str, year: int) -> dict:
    """Check whether a cited paper exists in the catalogue. Matches on title (case-insensitive,
    partial) and reports whether the year is correct. Use it to verify a citation before trusting it."""
    for p in CATALOGUE.values():
        if title.lower() in p["title"].lower() or p["title"].lower() in title.lower():
            return {"found": True, "title": p["title"], "arxiv_id": p["arxiv_id"],
                    "year_matches": p["year"] == year, "correct_year": p["year"]}
    return {"found": False}


@tool
def format_apa_citation(arxiv_id: str) -> str:
    """Format an APA-style reference for an arXiv preprint from its arXiv ID.
    The author list is abbreviated to the first author plus 'et al.'."""
    p = CATALOGUE.get(arxiv_id.replace("arXiv:", "").strip())
    if p is None:
        return f"Error: no paper {arxiv_id}"
    return f"{p['first_author']}, et al. ({p['year']}). {p['title']}. arXiv. https://arxiv.org/abs/{p['arxiv_id']}"


TOOLS = [search_papers, get_paper, check_citation, format_apa_citation]
