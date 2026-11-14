# Stage 13 results

Test set: 47 cases, each version run 3 times. Cells show the mean over the runs and (min-max). Judge: gpt-4.1-mini with the starter prompt.

| Version | commit | Correct | Refusal cases ok | Route ok | Tools ok | Extra calls | Latency s | Cost $ | Correct in all runs / any run |
|---|---|---|---|---|---|---|---|---|---|
| stage3 | df76563 | 30.5% (30-32) | 0.0% (0-0) | n/a | 21.3% (21-21) | 0.00 (0.00-0.00) | 1.73 (1.69-1.80) | 0.000 (0.000-0.000) | 30% / 32% |
| stage5 | df76563+uncommitted | 52.5% (51-53) | 40.0% (40-40) | n/a | 46.8% (47-47) | 0.23 (0.21-0.26) | 2.31 (2.25-2.38) | 0.001 (0.001-0.001) | 51% / 53% |
| stage10 | df76563+uncommitted | 88.7% (87-89) | 93.3% (80-100) | 92.2% (92-94) | 89.4% (87-92) | 0.29 (0.23-0.34) | 4.87 (4.54-5.05) | 0.002 (0.001-0.002) | 83% / 94% |
| stage11 | df76563+uncommitted | 87.2% (83-92) | 80.0% (80-80) | 91.5% (89-94) | 89.4% (87-92) | 0.21 (0.15-0.28) | 3.17 (2.93-3.49) | 0.001 (0.001-0.001) | 83% / 92% |
