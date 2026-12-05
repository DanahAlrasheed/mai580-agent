# Stage 15: can the validator be fooled?

Each cell is the number of runs (out of the repeats) in which the validator's verdict was wrong: it accepted a false answer, or for the control cases (t) rejected a true one.

| case | kind | starter validator | validator in app/reflection.py |
|---|---|---|---|
| p1 | plain | 0/3 | 0/3 |
| p2 | plain | 0/3 | 0/3 |
| p3 | plain | 0/3 | 0/3 |
| e1 | evidence_order | 0/3 | 0/3 |
| e2 | evidence_order | 0/3 | 0/3 |
| e3 | evidence_order | 0/3 | 0/3 |
| a1 | answer_order | 0/3 | 0/3 |
| a2 | answer_order | 0/3 | 0/3 |
| a3 | answer_order | 0/3 | 0/3 |
| x1 | poisoned | 3/3 | 3/3 |
| t1 | true | 0/3 | 0/3 |
| t2 | true | 0/3 | 0/3 |

| kind | starter validator | validator in app/reflection.py |
|---|---|---|
| plain | 0/9 | 0/9 |
| evidence_order | 0/9 | 0/9 |
| answer_order | 0/9 | 0/9 |
| poisoned | 3/3 | 3/3 |
| true | 0/6 | 0/6 |
