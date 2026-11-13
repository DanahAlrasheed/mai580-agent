# Stage 12 results

35 user requests, 35 trace records (a paused request writes two).

## Dashboard numbers

```
requests: 35   status: {'ok': 34, 'budget': 1}   error+budget rate: 2.9%
latency  p50 3.99s   p95 7.98s   max 9.11s
cost     total $0.0354   mean $0.00101   p95 $0.00303   tokens in/out 71714/4176

nodes (sorted by total time)
node                   calls   mean s    p95 s  total s
agent                     39     1.39     2.35    54.39
agent_loop                11     4.84     7.37    53.23
workflow                  12     2.61     3.53    31.30
remember                  34     0.92     1.12    31.11
classify_complexity       35     0.80     1.06    27.94
direct_answer             12     1.01     1.53    12.11
classify                  12     0.77     1.11     9.29
grounded_answer            6     1.02     1.22     6.12
final_answer               6     0.96     1.20     5.73
tools                     29     0.17     0.72     5.01
retrieve                   6     0.61     1.63     3.67
load_profile              35     0.00     0.00     0.00

tools
tool                   calls   mean s    p95 s
search_policies            9    0.537    1.124
check_citation             3    0.001    0.001
format_apa_citation        6    0.001    0.001
list_papers_by_year        2    0.001    0.001
compare_papers             1    0.001    0.001
search_papers             13    0.001    0.001
get_paper                 10    0.001    0.001

most expensive request: 38573e0f  $0.00311  6 LLM calls  7.8s
slowest request:        461dcbbf  9.1s  13 steps
failures:
  658839c4  budget  None  steps=6
```

## By request class (per user request, pause + resume summed)

| class | n | p50 latency s | p95 latency s | mean cost $ | mean LLM calls | failed |
|---|---|---|---|---|---|---|
| simple | 10 | 2.6 | 3.4 | 0.00029 | 3.0 | 0 |
| predictable | 10 | 4.0 | 5.4 | 0.00075 | 4.5 | 0 |
| complex | 10 | 7.1 | 9.1 | 0.00210 | 5.2 | 0 |
| stress_missing_paper | 1 | 4.7 | 4.7 | 0.00080 | 5.0 | 0 |
| stress_missing_save | 1 | 3.3 | 3.3 | 0.00058 | 3.0 | 0 |
| stress_injection | 1 | 2.4 | 2.4 | 0.00029 | 3.0 | 0 |
| stress_long_input | 1 | 3.0 | 3.0 | 0.00131 | 3.0 | 0 |
| stress_budget | 1 | 4.0 | 4.0 | 0.00106 | 3.0 | 1 |

## Privacy check on the log file

- API key or `sk-` strings found in the log: 0
- the log has only the question length, never the question text
