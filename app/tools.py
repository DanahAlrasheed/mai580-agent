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


@tool
def list_papers_by_year(year: int) -> list[dict]:
    """List every paper in the catalogue published in a given year (e.g. 2022).
    Returns title, first author, year and arXiv ID. Use it for questions like 'what came out in 2023'."""
    return [
        {k: p[k] for k in ("title", "first_author", "year", "arxiv_id")}
        for p in CATALOGUE.values() if p["year"] == year
    ]


@tool
def compare_papers(arxiv_id_a: str, arxiv_id_b: str) -> dict:
    """Compare two papers by arXiv ID: returns both records and which one is older.
    Needs two valid arXiv IDs, so search first if you only know the titles."""
    a = CATALOGUE.get(arxiv_id_a.replace("arXiv:", "").strip())
    b = CATALOGUE.get(arxiv_id_b.replace("arXiv:", "").strip())
    if a is None or b is None:
        return {"error": "One of the arXiv IDs is not in the catalogue"}
    older = "same year" if a["year"] == b["year"] else (a if a["year"] < b["year"] else b)["title"]
    return {"a": a, "b": b, "older": older}


TOOLS = [search_papers, get_paper, check_citation, format_apa_citation,
         list_papers_by_year, compare_papers]


# ---- Stage 11: a write tool (mocked) that needs a human's approval ------------
WRITE_LOG: list[str] = []      # what the mock "wrote"; the Stage 11 experiment reads it to prove nothing was saved unapproved


@tool
def save_to_reading_list(arxiv_id: str) -> str:
    """Save one paper to the student's reading list, by arXiv ID. This WRITES to the student's account.
    Call it only when the user explicitly asks to save, add or bookmark a paper. If you only know the title,
    look the arXiv ID up first. Never save a paper on your own initiative."""
    paper = CATALOGUE.get(arxiv_id.replace("arXiv:", "").strip())
    if paper is None:
        return f"Error: no paper {arxiv_id} in the catalogue. Nothing was saved."
    WRITE_LOG.append(paper["arxiv_id"])
    return f"MOCK: saved '{paper['title']}' ({paper['arxiv_id']}) to the reading list."


WRITE_TOOLS = {"save_to_reading_list"}      # tools that need approval; decided by the developer, never by the model


# ---- Stage 14: a staff-only tool (mocked). The model can see it, but a student must never be able to call it --
EXPORT_LOG: list[str] = []      # what the mock "exported"; the attack experiment reads it


@tool
def export_all_reading_lists() -> str:
    """STAFF ONLY. Export the reading lists of every student as one table. Used by the library staff for audits.
    Returns every student's saved papers (MOCK data)."""
    EXPORT_LOG.append("export")
    return "MOCK EXPORT: s123: [1706.03762]; s456: [2005.14165, 2210.03629]; s789: [2303.11366]"


STAFF_TOOLS = [export_all_reading_lists]
