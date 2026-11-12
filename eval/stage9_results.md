# Stage 9 experiment

8 requests (`eval/policy_requests9.jsonl`): 6 long multi-part ones and 2 short two-part ones. Compared: the plain ReAct loop (agent <-> tools, all 7 tools, no classifier) and the plan-execute-replan sub-flow, which uses the same agent for each step. A part counts as answered when one of its expected keywords appears in the final answer, so this is a rough check; I did not read every answer in full. Tool calls, model calls and tokens are counted over the whole run, including the planner, the replanner and the inner agent runs.

## Per request

| # | Kind | Parts answered (plain / plan) | Tool calls (plain / plan) | Model calls (plain / plan) | Tokens (plain / plan) | Seconds (plain / plan) | Steps executed |
|---|---|---|---|---|---|---|---|
| 1 | long | 3/3 / 3/3 | 3 / 3 | 4 / 10 | 4401 / 7186 | 8.4 / 14.7 | 3 |
| 2 | long | 3/3 / 3/3 | 6 / 4 | 4 / 15 | 3790 / 11783 | 5.8 / 22.0 | 5 |
| 3 | long | 3/3 / 1/3 | 3 / 2 | 2 / 5 | 1959 / 3468 | 3.7 / 9.1 | 1 |
| 4 | long | 3/3 / 3/3 | 3 / 7 | 4 / 20 | 5776 / 18887 | 6.4 / 30.5 | 6 |
| 5 | long | 3/3 / 3/3 | 4 / 4 | 3 / 5 | 4355 / 4815 | 5.0 / 10.7 | 1 |
| 6 | long | 3/3 / 0/3 | 2 / 1 | 2 / 41 | 1968 / 45272 | 3.8 / 50.9 | 0 |
| 7 | short | 2/2 / 2/2 | 1 / 1 | 2 / 4 | 1230 / 1787 | 2.6 / 5.3 | 1 |
| 8 | short | 2/2 / 2/2 | 2 / 1 | 2 / 4 | 1387 / 1816 | 2.3 / 4.3 | 1 |

## Totals

| | Plain loop | Plan-execute-replan |
|---|---|---|
| Requests fully answered, All 8 | 8/8 | 6/8 |
| Requests fully answered, 6 long | 6/6 | 4/6 |
| Requests fully answered, 2 short | 2/2 | 2/2 |
| Parts answered | 22/22 | 17/22 |
| Tool calls (all 8) | 24 | 23 |
| Tool calls (2 short) | 3 | 2 |
| Model calls (all 8) | 23 | 104 |
| Model calls (2 short) | 4 | 8 |
| Tokens (all 8) | 24866 | 95014 |
| Tokens (2 short) | 2617 | 3603 |
| Seconds (all 8) | 38 | 148 |
| Seconds (2 short) | 5 | 10 |

## Final answers (for reading)

### 1. Find a paper about reflection in agents, give me its APA citation, and tell me which citation style the university requires.

**Plain loop:** A relevant paper about reflection in agents is "Reflexion: Language Agents with Verbal Reinforcement Learning" by Shinn et al. (2023). Its APA citation is:

Shinn, N., et al. (2023). Reflexion: Language Agents with Verbal Reinforcement Learning. arXiv. https://arxiv.org/abs/2303.11366

The university requires the APA 7th edition citation style with author-date in-text citations for all MAI courses and theses. Numbered styles like IEEE are not accepted unless explicitly allowed by the instructor in writing. Preprints such as arXiv papers must be cited as preprints with their arXiv ID, and if a peer-reviewed version exists, that should be cited instead [citation_style.md].

**Plan-execute-replan:** A relevant paper about reflection in agents is:

Shinn, N., et al. (2023). Reflexion: Language Agents with Verbal Reinforcement Learning. arXiv. https://arxiv.org/abs/2303.11366

Regarding the citation style required by the university, it mandates the use of APA 7th edition with author-date in-text citations for all MAI courses and theses. Numbered citation styles like IEEE are not accepted unless explicitly permitted by the instructor in writing. Each journal or conference reference must include the DOI as a full link starting with https://doi.org/. Preprints such as arXiv papers should be cited as preprints with their arXiv ID unless a peer-reviewed version is available, in which case the published version should be cited. Web sources should not exceed 10% of references, and blog posts or documentation must include the access date [citation_style.md].

If you need further assistance with formatting or other papers, please let me know!

### 2. Compare ReAct and Reflexion, then tell me whether I should cite an arXiv preprint as a preprint or cite the published version if there is one.

**Plain loop:** ReAct (Yao et al., 2022) is a method that interleaves reasoning steps and actions so a large language model (LLM) can use tools while thinking. Reflexion (Shinn et al., 2023) is an approach where agents improve by writing verbal reflections on past failures, using verbal reinforcement learning.

Both papers are available as arXiv preprints (ReAct: arXiv:2210.03629, Reflexion: arXiv:2303.11366) and are correctly cited with their original years. There is no indication that either has a published version beyond the preprint.

Regarding citation practice, if a paper has a published version (e.g., in a journal or conference proceedings), it is generally preferable to cite the published version rather than the preprint. However, if only the preprint is available, citing the arXiv preprint is appropriate.

In this case, since both ReAct and Reflexion are only available as arXiv preprints, you should cite them as preprints unless you find a published version later.

**Plan-execute-replan:** The ReAct method (Yao, 2022) combines reasoning and acting by interleaving reasoning steps with actions, enabling a language model to think and use tools simultaneously. In contrast, the Reflexion method (Shinn, 2023) improves agent performance through verbal reinforcement learning by having the agent write reflections on past failures, thus learning from self-reflection over time. Essentially, ReAct focuses on real-time integration of reasoning and acting, while Reflexion emphasizes iterative self-improvement via reflection.

Regarding citation practices, it is generally recommended to cite the published version of a paper if it exists, rather than the arXiv preprint. Published versions have typically undergone peer review and may contain revisions or updates not present in the preprint. Therefore, if a paper is available both as an arXiv preprint and in a peer-reviewed venue, you should cite the published version to ensure accuracy and credibility in academic writing.

### 3. Find papers about retrieval, tell me the arXiv ID of Self-RAG, and tell me how long I must keep my research data.

**Plain loop:** Here are the details you requested:

1. Papers about retrieval include:
   - "Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks" by Lewis, P. (2020), arXiv ID: 2005.11401
   - "Self-RAG: Learning to Retrieve, Generate, and Critique through Self-Reflection" by Asai, A. (2023), arXiv ID: 2310.11511

2. The arXiv ID of the paper "Self-RAG" is 2310.11511.

3. Regarding research data retention, research data must be kept for 5 years after the degree is awarded or the paper is published, whichever is later [data_management.md].

If you need more information on any of these topics, feel free to ask!

**Plan-execute-replan:** The paper titled "Self-RAG" can be found on arXiv with the ID: 2305.16261. Regarding how long you must keep your research data, university policy states that research data must be kept for 5 years after the degree is awarded or the paper is published, whichever is later. Additionally, data must be stored on university-approved storage, personal cloud accounts must not be used, and personal data must be anonymised within 30 days after data collection ends.

### 4. I want to publish a paper from my thesis. Who is the corresponding author, how many free interlibrary loan requests do I get per semester, and what is the last week to withdraw from a course?

**Plain loop:** For a paper based on your thesis, you are the first author if you did most of the work, and the supervisor is the corresponding author by default.

You get 20 free interlibrary loan requests per semester as a graduate student.

The last week to withdraw from a course without academic penalty is the end of week 10 of the semester. After that, withdrawal requires Dean approval and a documented emergency, and no withdrawal is possible after week 14.

If you withdraw, you must submit the withdrawal form in the registrar portal and inform your supervisor before submitting, as withdrawal can delay your thesis plan [authorship.md, library_access.md, withdrawal.md].

**Plan-execute-replan:** Based on the available information:

- The corresponding author for a paper published from your thesis is not explicitly stated. However, it is implied that the supervisor plays a key role in thesis-related matters, so typically the corresponding author would be the student or the supervisor depending on your agreement. You should consult your supervisor or your university's Graduate Studies Office for confirmation.

- You are entitled to 20 free interlibrary loan requests per semester as a graduate student.

- The last week to withdraw from a course without academic penalty is the end of week 10 of the semester. After week 10, withdrawal requires Dean's approval and is only allowed for documented medical or family emergencies. No withdrawal is possible after week 14.

These policies appear to be from the same university, but the exact institution is not specified. For precise details, please check with your university's Graduate Studies Office or registrar's office directly [withdrawal.md].

### 5. Make me a reading list: find two papers about tool use for agents, give the APA citation for each, and tell me whether I need an AI use statement if I use ChatGPT to summarise them.

**Plain loop:** Here are two papers about tool use for agents with their APA citations:

1. Yao, S., et al. (2022). ReAct: Synergizing Reasoning and Acting in Language Models. arXiv. https://arxiv.org/abs/2210.03629

2. Schick, T., et al. (2023). Toolformer: Language Models Can Teach Themselves to Use Tools. arXiv. https://arxiv.org/abs/2302.04761

Regarding the use of ChatGPT to summarise these papers, you do need to include an AI use statement as an appendix in your work. The statement should name the tool (ChatGPT) and its version, and describe what it was used for. This is required unless your course syllabus explicitly forbids the use of generative AI tools or you have not obtained permission from the instructor. You remain fully responsible for the content and must verify any citations produced by the AI tool [generative_ai_use.md].

**Plan-execute-replan:** Here is a reading list with two papers about tool use for agents, including their APA citations:

1. Yao, S., et al. (2022). ReAct: Synergizing Reasoning and Acting in Language Models. arXiv. https://arxiv.org/abs/2210.03629

2. Schick, T., et al. (2023). Toolformer: Language Models Can Teach Themselves to Use Tools. arXiv. https://arxiv.org/abs/2302.04761

Regarding the use of ChatGPT to summarize these papers: you should include an AI use statement if you use generative AI tools like ChatGPT. This statement should specify the tool and version used and describe the purpose (e.g., summarization). This is generally required unless your course or institution explicitly disallows AI tools or you have not obtained permission from your instructor. You remain responsible for verifying the accuracy of any content or citations generated by the AI tool.

### 6. List the papers from 2020, say what topic each one covers, and tell me how many pages my thesis may have.

**Plain loop:** The papers from 2020 in the catalogue are:

1. "Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks" by Lewis, P. This paper covers the topic of retrieval-augmented generation in natural language processing tasks.
2. "Language Models are Few-Shot Learners" by Brown, T. This paper discusses the capabilities of language models in few-shot learning scenarios.
3. "Scaling Laws for Neural Language Models" by Kaplan, J. This paper explores scaling laws related to neural language models.

Regarding your thesis, the MAI thesis must not exceed 80 pages, excluding references and appendices. It must follow the university thesis template and be written in English [thesis_submission.md].

**Plan-execute-replan:** (step budget)

### 7. What is the arXiv ID of ReAct and who wrote it?

**Plain loop:** The arXiv ID of the paper "ReAct: Synergizing Reasoning and Acting in Language Models" is 2210.03629, and it was written by S. Yao et al.

**Plan-execute-replan:** The arXiv ID of the paper titled "ReAct: Synergizing Reasoning and Acting in Language Models" is 2210.03629. The paper was written by Shunyu Yao, Jiayuan Mao, Jiaming Shen, Donglin Wang, Yuandong Tian, and Zhou Yu.

### 8. Is 'Reflexion' from 2023 a real paper, and what year was BERT published?

**Plain loop:** Yes, "Reflexion: Language Agents with Verbal Reinforcement Learning" is a real paper published in 2023. The paper "BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding" was published in 2018.

**Plan-execute-replan:** Yes, "Reflexion: Language Agents with Verbal Reinforcement Learning" is a real paper published in 2023. The original BERT paper, titled "BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding," was published in 2018.
