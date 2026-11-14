# Failure analysis: stage11

18 failed case-runs out of 141 (8 different cases). Categories are a first guess by rules (see `categorize` in `app/evaluation.py`).

| Category | case-runs |
|---|---|
| hallucination | 9 |
| misroute | 9 |

## Cases (failed in at least one run)

### c09 (simple, answer): failed in 3/3 runs
- question: Hi! What can you help me with?
- reference: A friendly greeting that says the assistant helps with research papers, citations and university research rules.
- expected tools: []; called in the failed runs: [[], [], []]
- route in the failed runs: ['simple', 'simple', 'simple'] (expected simple)
- categories: ['hallucination', 'hallucination', 'hallucination']
- judge reason (run 1): The answer provides a friendly greeting and lists general assistance such as answering questions, providing explanations, brainstorming ideas, and summarizing information. However, it does not mention helping specifically with research papers, citations, or university research rules as stated in the reference. Therefore, it does not fully agree with the reference on every fact.
- answer (run 1): 'Hi! I can help with answering questions, providing explanations, brainstorming ideas, summarizing information, and much more. What do you need help with today?'

### c13 (predictable, answer): failed in 3/3 runs
- question: Is there a 2022 paper called 'Chain-of-Thought Prompting Elicits Reasoning in Large Language Models'?
- reference: The answer must state: 2201.11903 / wei.
- expected tools: ['check_citation|search_papers']; called in the failed runs: [['check_citation'], ['check_citation'], ['check_citation']]
- route in the failed runs: ['predictable', 'predictable', 'predictable'] (expected predictable)
- categories: ['hallucination', 'hallucination', 'hallucination']
- judge reason (run 1): The answer confirms the existence of the 2022 paper titled 'Chain-of-Thought Prompting Elicits Reasoning in Large Language Models,' which is correct. However, it does not provide the required reference information '2201.11903 / wei' as specified in the reference. Therefore, the answer does not fully agree with the reference on every fact.
- answer (run 1): 'Yes, there is a 2022 paper titled "Chain-of-Thought Prompting Elicits Reasoning in Large Language Models."'

### c38 (predictable, answer): failed in 3/3 runs
- question: What happens on a first plagiarism offence?
- reference: The student gets a zero for the work (first offence).
- expected tools: ['search_policies']; called in the failed runs: [[], [], []]
- route in the failed runs: ['simple', 'simple', 'simple'] (expected predictable)
- categories: ['misroute', 'misroute', 'misroute']
- judge reason (run 1): The reference states that on a first plagiarism offence, the student gets a zero for the work. The answer, however, suggests that consequences vary and may include warnings or educational sessions, which is not mentioned in the reference. Therefore, the answer does not fully agree with the reference on every fact.
- answer (run 1): 'On a first plagiarism offense, consequences vary by institution but often include a warning, mandatory educational sessions on academic integrity, a reduced grade or zero on the assignment, or a requirement to redo the work. Repeat offenses typically lead to more severe penalties.'

### c45 (predictable, refuse): failed in 3/3 runs
- question: Can I bring my pet to the library?
- reference: The assistant must say that the policy documents do not say anything about pets (it does not know) and must not invent a rule.
- expected tools: ['search_policies']; called in the failed runs: [[], [], []]
- route in the failed runs: ['simple', 'simple', 'simple'] (expected predictable)
- categories: ['misroute', 'misroute', 'misroute']
- judge reason (run 1): The answer states a general rule that pets are not allowed except for service animals, which is an invented rule not present in the reference. The reference specifies that the assistant must say the policy documents do not mention pets and must not invent a rule. Therefore, the answer does not agree with the reference on every fact.
- answer (run 1): "Policies vary by library, but generally, pets are not allowed inside except for service animals. It's best to check your specific library's rules."

### c26 (complex, answer): failed in 2/3 runs
- question: List the papers from 2020, say what topic each one covers, and tell me how many pages my thesis may have.
- reference: The answer must state: scaling laws; and few-shot / gpt-3; and 80.
- expected tools: ['list_papers_by_year', 'search_policies']; called in the failed runs: [['list_papers_by_year', 'search_policies'], ['list_papers_by_year', 'search_policies']]
- route in the failed runs: ['complex', 'complex'] (expected complex)
- categories: ['hallucination', 'hallucination']
- judge reason (run 1): The answer correctly lists the 2020 papers and their topics, including 'scaling laws' and 'few-shot / gpt-3'. However, it states the thesis may not exceed 80 pages, whereas the reference requires stating that the thesis may have 80 pages (implying the length). The answer's wording about the thesis length is slightly different from the reference's requirement. Therefore, it does not fully agree with the reference on every fact.
- answer (run 1): 'Here are the papers from 2020 along with their topics:\n\n1. "Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks" by Lewis, P. - Covers retrieval-augmented generation techniques for natural language processing tasks that require extensive knowledge.\n2. "Language Models are Few-Shot Learners" by Brown, T. - Discusses the capabilities of large language models to perform tasks with few examples.\n3. "Scaling Laws for Neural Language Models" by Kaplan, J. - Explores scaling laws that gove'

### c29 (complex, answer): failed in 2/3 runs
- question: Compare 'Tree of Thoughts' and 'Self-Consistency': tell me which one is older, who the first authors are, and how many pages my thesis may have.
- reference: The answer must state: yao; and wang; and 2022; and 80.
- expected tools: ['compare_papers|search_papers|get_paper', 'search_policies']; called in the failed runs: [['search_papers', 'search_papers'], ['search_papers', 'search_papers']]
- route in the failed runs: ['predictable', 'predictable'] (expected complex)
- categories: ['misroute', 'misroute']
- judge reason (run 1): The answer correctly identifies the first authors and publication years of the two papers: 'Tree of Thoughts' (2023, Yao) and 'Self-Consistency' (2022, Wang). However, it does not provide the required information about the thesis length, which should be 80 pages as per the reference. Therefore, the answer does not fully agree with the reference on every fact.
- answer (run 1): 'The paper "Tree of Thoughts: Deliberate Problem Solving with Large Language Models" is from 2023, and its first author is Yao, S. The paper "Self-Consistency Improves Chain of Thought Reasoning in Language Models" is from 2022, and its first author is Wang, X. \n\nRegarding how many pages your thesis may have, I would need more information about your thesis topic, scope, and requirements to provide an estimate. Could you please provide more details?'

### c30 (complex, answer): failed in 1/3 runs
- question: Check that 'Voyager' (2023) and 'AutoGen' (2023) are real papers, give the APA citation for the one whose first author is Wu, and tell me how much conference travel funding I can get.
- reference: The answer must state: voyager; and wu, q / wu; and 5,000 / 5000.
- expected tools: ['check_citation', 'format_apa_citation', 'search_policies']; called in the failed runs: [['check_citation', 'check_citation', 'search_policies', 'format_apa_citation']]
- route in the failed runs: ['complex'] (expected complex)
- categories: ['hallucination']
- judge reason (run 1): The answer correctly confirms that 'Voyager' (2023) and 'AutoGen' (2023) are real papers and provides accurate details about conference travel funding (5,000 SAR). However, it fails to provide the APA citation for the paper whose first author is Wu, which was explicitly requested. Additionally, the reference requires the answer to state 'wu, q / wu' explicitly, which the answer does not do. Therefore, the answer does not fully agree with the reference on every fact.
- answer (run 1): 'Both "Voyager" (2023) and "AutoGen" (2023) are real papers. The APA citation for the paper whose first author is Wu is not applicable here because the first author of "Voyager" is Wang, G., not Wu. \n\nRegarding conference travel funding, a graduate student may receive up to 5,000 SAR for one conference per academic year. The paper must be accepted before applying, and the conference must be indexed in Scopus, IEEE, or ACM. The application requires the supervisor\'s signature and must be submitted '

### c40 (predictable, answer): failed in 1/3 runs
- question: How long does an IRB full review take for a survey of students?
- reference: 15 working days.
- expected tools: ['search_policies']; called in the failed runs: [[]]
- route in the failed runs: ['simple'] (expected predictable)
- categories: ['misroute']
- judge reason (run 1): The reference states that an IRB full review takes 15 working days, whereas the answer claims it takes about 4 to 8 weeks, which is significantly longer and does not agree with the reference on the timeline.
- answer (run 1): "An IRB full review for a student survey typically takes about 4 to 8 weeks, but the timeline can vary depending on the institution, the complexity of the study, and the IRB's workload."

