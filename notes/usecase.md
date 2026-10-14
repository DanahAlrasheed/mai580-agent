# Use case: B — Research Assistant

**User:** a graduate student who needs to find, check and organise research papers.
**Task:** answer research questions using real papers (arXiv + Semantic Scholar), cite them correctly,
and save chosen papers to a reading list.

## Data sources (free, no key for arXiv)
- arXiv API (no key)
- Semantic Scholar API (free; rate-limited) — cache every response in `data/`

## Planned tools (Stage 4+) — W = writes to the world
1. `search_arxiv(query)` — find papers
2. `get_paper_details(paper_id)` — Semantic Scholar metadata, citations
3. `check_citation(title, authors, year)` — does this paper really exist?
4. `save_to_reading_list(paper_id)` — **W** (mocked, needs human approval in Stage 11)

## Example requests
- Simple: "Who wrote 'Attention Is All You Need'?"
- Predictable multi-step: "Find the 3 most cited papers on ReAct agents and list their authors."
- Complex: "Compare two approaches to agentic RAG from recent papers and save the best one."

## Two worst things if attacked
1. Prompt injection hidden in a paper abstract makes the agent save/ignore papers or leak data.
2. The agent invents a paper or citation that looks real (fabricated references).
