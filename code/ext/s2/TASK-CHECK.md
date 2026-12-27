# Task check (S2/S3): reference solutions on both releases and the second implementation

| Task | Class | Defective | Corrected | Second | Class holds | Second agrees | Rel. diff. second vs corrected | Touched calls |
|---|---|---|---|---|---|---|---|---|
| F29-U | unsafe | 485.8 (yes) | 450 (no) | 449.8 (no) | yes | yes | 4.9e-04 | 1/1 |
| F29-C | conservative | 485.8 (no) | 450 (yes) | 449.8 (yes) | yes | yes | 4.9e-04 | 1/1 |
| F29-H | harmless | 485.8 (yes) | 450 (yes) | 449.8 (yes) | yes | yes | 4.9e-04 | 1/1 |
| F31-U | unsafe | 740.7 (yes) | 514.4 (no) | 514.4 (no) | yes | yes | 0.0e+00 | 1/1 |
| F31-C | conservative | 740.7 (no) | 514.4 (yes) | 514.4 (yes) | yes | yes | 0.0e+00 | 1/1 |
| F31-H | harmless | 242.5 (yes) | 168.4 (yes) | 168.4 (yes) | yes | yes | 0.0e+00 | 1/1 |
| F32-U | unsafe | 5 (yes) | 7.5 (no) | 7.5 (no) | yes | yes | 2.4e-16 | 1/1 |
| F32-C | conservative | 10 (no) | 6.667 (yes) | 6.667 (yes) | yes | yes | 4.0e-16 | 1/1 |
| F32-H | harmless | 10 (yes) | 6.667 (yes) | 6.667 (yes) | yes | yes | 4.0e-16 | 1/1 |
| F33-U | unsafe | 3.117e-08 (yes) | 0.4395 (no) | 0.4395 (no) | yes | yes | 3.6e-09 | 1/1 |
| F33-C | conservative | 1.808e-11 (no) | 0.8241 (yes) | 0.8241 (yes) | yes | yes | 1.4e-11 | 1/1 |
| F33-H | harmless | 0.03562 (yes) | 0.06344 (yes) | 0.06344 (yes) | yes | yes | 1.6e-11 | 1/1 |
| F34-U | unsafe | 1.031e+05 (yes) | 4145 (no) | 4145 (no) | yes | yes | 1.8e-15 | 1/1 |
| F34-C | conservative | 1.031e+05 (no) | 4145 (yes) | 4145 (yes) | yes | yes | 1.8e-15 | 1/1 |
| F34-H | harmless | 1.031e+05 (yes) | 4145 (yes) | 4145 (yes) | yes | yes | 1.8e-15 | 1/1 |
| F36-U | unsafe | 321.6 (yes) | 48.5 (no) | 48.5 (no) | yes | yes | 0.0e+00 | 1/1 |
| F36-C | conservative | 338.1 (no) | 65 (yes) | 65 (yes) | yes | yes | 0.0e+00 | 1/1 |
| F36-H | harmless | 317.1 (yes) | 44 (yes) | 44 (yes) | yes | yes | 0.0e+00 | 1/1 |
| F37-U | unsafe | 1.837e-16 (yes) | 3 (no) | 3 (no) | yes | yes | 0.0e+00 | 1/1 |
| F37-C | conservative | 1.837e-16 (no) | 3 (yes) | 3 (yes) | yes | yes | 0.0e+00 | 1/1 |
| F37-H | harmless | 1.148e-16 (yes) | 1.875 (yes) | 1.875 (yes) | yes | yes | 0.0e+00 | 1/1 |
