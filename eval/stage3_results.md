# Stage 3 experiment: routing accuracy

## v1 (short descriptions): accuracy 80% (16/20)

Confusion (true -> predicted, only mistakes):

| true | predicted | count |
|---|---|---|
| paper_details | reading_help | 2 |
| paper_details | citation | 1 |
| citation | reading_help | 1 |

Mistakes:

- "Summarise the main idea of the Self-RAG paper" true=paper_details predicted=reading_help
- "How many citations does Attention Is All You Need have?" true=paper_details predicted=citation
- "What is the difference between a DOI and an arXiv ID when citing?" true=citation predicted=reading_help
- "Compare ReAct and Reflexion" true=paper_details predicted=reading_help

## v2 (detailed descriptions): accuracy 100% (20/20)

Confusion (true -> predicted, only mistakes):

| true | predicted | count |
|---|---|---|

Mistakes:

