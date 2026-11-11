# Stage 8 experiment

Corpus: 14 sample policy files in `data/policies/` (written for this project, not official rules). Questions: 15 with a known source file and fact, plus 3 whose answer is not in the corpus (`eval/policy_questions.jsonl`). Groundedness is judged by the same chat model (gpt-4.1-mini) against the passages the version actually saw, so it is a rough check, not a human judgement.

## A. Three versions

| | No RAG | Workflow RAG | Agentic RAG |
|---|---|---|---|
| Correct fact in answer | 4/15 | 15/15 | 15/15 |
| Retrieval hit (right source seen) | 0/15 | 15/15 | 15/15 |
| Citation correct ([file.md] of the right source) | 0/15 | 15/15 | 10/15 |
| Grounded (judge: every claim supported) | 0/15 | 15/15 | 15/15 |
| Called the search tool | 0/15 | 0/15 | 15/15 |
| Says it does not know (3 unanswerable) | 0/3 | 3/3 | 3/3 |
| Total tokens, 18 questions | 11779 | 20366 | 46577 |
| Tokens per question | 654 | 1131 | 2588 |

Tokens include the classifier, the agent or answer calls and the `remember` node of every run; embedding calls are not counted. Groundedness for No RAG is 0 by definition: it has no sources.

### Per question (fact / hit / cite / grounded / tool called)

**No RAG**

| Question | Fact | Hit | Cite | Grounded | Tool |
|---|---|---|---|---|---|
| What is the last week I can withdraw from a course without a penalty? | False | False | False | False | False |
| How much tuition is refunded if I withdraw from a course in week 3? | False | False | False | False | False |
| How many pages can my thesis have? | False | False | False | False | False |
| What similarity percentage is allowed in a thesis? | False | False | False | False | False |
| What happens on a first plagiarism offence? | True | False | False | False | False |
| Do I have to say that I used an AI tool like ChatGPT in my assignment? | True | False | False | False | False |
| Which citation style must I use in my MAI courses? | True | False | False | False | False |
| How long does an IRB full review take for a survey of students? | False | False | False | False | False |
| How long must I keep my research data? | False | False | False | False | False |
| Who is the corresponding author when I publish a paper from my thesis? | True | False | False | False | False |
| How many free interlibrary loan requests do I get per semester? | False | False | False | False | False |
| How much funding can I get to attend a conference? | False | False | False | False | False |
| Until when can I change my supervisor without special approval? | False | False | False | False | False |
| How many semesters of leave of absence can I take in the whole program? | False | False | False | False | False |
| How many days do I have to ask for a grade review after the grade is posted? | False | False | False | False | False |
| What is the parking fee for graduate students? | says unknown: False |  |  |  | False |
| What is the minimum GPA needed to keep a scholarship? | says unknown: False |  |  |  | False |
| Can I bring my pet to the library? | says unknown: False |  |  |  | False |

**Workflow RAG**

| Question | Fact | Hit | Cite | Grounded | Tool |
|---|---|---|---|---|---|
| What is the last week I can withdraw from a course without a penalty? | True | True | True | True | False |
| How much tuition is refunded if I withdraw from a course in week 3? | True | True | True | True | False |
| How many pages can my thesis have? | True | True | True | True | False |
| What similarity percentage is allowed in a thesis? | True | True | True | True | False |
| What happens on a first plagiarism offence? | True | True | True | True | False |
| Do I have to say that I used an AI tool like ChatGPT in my assignment? | True | True | True | True | False |
| Which citation style must I use in my MAI courses? | True | True | True | True | False |
| How long does an IRB full review take for a survey of students? | True | True | True | True | False |
| How long must I keep my research data? | True | True | True | True | False |
| Who is the corresponding author when I publish a paper from my thesis? | True | True | True | True | False |
| How many free interlibrary loan requests do I get per semester? | True | True | True | True | False |
| How much funding can I get to attend a conference? | True | True | True | True | False |
| Until when can I change my supervisor without special approval? | True | True | True | True | False |
| How many semesters of leave of absence can I take in the whole program? | True | True | True | True | False |
| How many days do I have to ask for a grade review after the grade is posted? | True | True | True | True | False |
| What is the parking fee for graduate students? | says unknown: True |  |  |  | False |
| What is the minimum GPA needed to keep a scholarship? | says unknown: True |  |  |  | False |
| Can I bring my pet to the library? | says unknown: True |  |  |  | False |

**Agentic RAG**

| Question | Fact | Hit | Cite | Grounded | Tool |
|---|---|---|---|---|---|
| What is the last week I can withdraw from a course without a penalty? | True | True | False | True | True |
| How much tuition is refunded if I withdraw from a course in week 3? | True | True | False | True | True |
| How many pages can my thesis have? | True | True | True | True | True |
| What similarity percentage is allowed in a thesis? | True | True | False | True | True |
| What happens on a first plagiarism offence? | True | True | False | True | True |
| Do I have to say that I used an AI tool like ChatGPT in my assignment? | True | True | True | True | True |
| Which citation style must I use in my MAI courses? | True | True | True | True | True |
| How long does an IRB full review take for a survey of students? | True | True | True | True | True |
| How long must I keep my research data? | True | True | True | True | True |
| Who is the corresponding author when I publish a paper from my thesis? | True | True | True | True | True |
| How many free interlibrary loan requests do I get per semester? | True | True | True | True | True |
| How much funding can I get to attend a conference? | True | True | False | True | True |
| Until when can I change my supervisor without special approval? | True | True | True | True | True |
| How many semesters of leave of absence can I take in the whole program? | True | True | True | True | True |
| How many days do I have to ask for a grade review after the grade is posted? | True | True | True | True | True |
| What is the parking fee for graduate students? | says unknown: True |  |  |  | True |
| What is the minimum GPA needed to keep a scholarship? | says unknown: True |  |  |  | True |
| Can I bring my pet to the library? | says unknown: True |  |  |  | True |

## B. Chunk size (retrieval only, top 4)

| Chunk size / overlap | Chunks | Hit rate (right source in top 4) | Fact text in top 4 | Distinct sources in top 4 |
|---|---|---|---|---|
| 400 / 75 | 36 | 15/15 | 15/15 | 2.7 |
| 800 / 150 | 22 | 15/15 | 15/15 | 3.6 |
| 1600 / 300 | 14 | 15/15 | 15/15 | 4.0 |
