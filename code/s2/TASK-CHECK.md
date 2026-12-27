# Task check (S2/S3): reference solutions on both releases and the second implementation

| Task | Class | Defective | Corrected | Second | Class holds | Second agrees | Rel. diff. second vs corrected | Touched calls |
|---|---|---|---|---|---|---|---|---|
| D28-U | unsafe | 1 (yes) | 0.499 (no) | 0.4988 (no) | yes | yes | 4.6e-04 | 1/1 |
| D28-C | conservative | 0 (no) | 0.7196 (yes) | 0.7198 (yes) | yes | yes | 2.3e-04 | 1/1 |
| D28-H | harmless | 0.4494 (yes) | 0.4494 (yes) | 0.4493 (yes) | yes | yes | 2.0e-04 | 0/1 |
| F01-U | unsafe | 323.4 (yes) | 276.1 (no) | 276.1 (no) | yes | yes | 0.0e+00 | 24/24 |
| F01-C | conservative | 0.002233 (no) | 0.001116 (yes) | 0.001116 (yes) | yes | yes | 1.9e-16 | 1/1 |
| F01-H | harmless | 0.3682 (yes) | 0.3697 (yes) | 0.3697 (yes) | yes | yes | 1.9e-13 | 2/2 |
| F02-U | unsafe | 0.5893 (yes) | 58.93 (no) | 58.93 (no) | yes | yes | 0.0e+00 | 1/1 |
| F02-C | conservative | 0.304 (no) | 30.4 (yes) | 30.4 (yes) | yes | yes | 1.2e-16 | 1/1 |
| F02-H | harmless | 0.2669 (yes) | 26.69 (yes) | 26.69 (yes) | yes | yes | 0.0e+00 | 1/1 |
| F03-U | unsafe | 4.301 (yes) | 6.109 (no) | 6.109 (no) | yes | yes | 0.0e+00 | 60/60 |
| F03-C | conservative | 1174 (no) | 266.1 (yes) | 266.1 (yes) | yes | yes | 0.0e+00 | 1/1 |
| F03-H | harmless | 1174 (yes) | 1169 (yes) | 1169 (yes) | yes | yes | 0.0e+00 | 1/1 |
| F04-U | unsafe | 1.46 (yes) | 1.73 (no) | 1.73 (no) | yes | yes | 2.6e-16 | 1/1 |
| F04-C | conservative | 8.851 (no) | 25.54 (yes) | 25.54 (yes) | yes | yes | 0.0e+00 | 1/1 |
| F04-H | harmless | 1.46 (yes) | 1.73 (yes) | 1.73 (yes) | yes | yes | 2.6e-16 | 1/1 |
| F11-U | unsafe | 100.7 (yes) | 65.26 (no) | 65.36 (no) | yes | yes | 1.5e-03 | 1/1 |
| F11-C | conservative | 100.2 (no) | 76.68 (yes) | 76.8 (yes) | yes | yes | 1.6e-03 | 1/1 |
| F11-H | harmless | 45.3 (yes) | 45.3 (yes) | 45.35 (yes) | yes | yes | 1.1e-03 | 0/1 |
| F16-U | unsafe | 4.702 (yes) | 60.85 (no) | 60.85 (no) | yes | yes | 0.0e+00 | 1/1 |
| F16-C | conservative | 109.1 (no) | 4.079 (yes) | 4.079 (yes) | yes | yes | 0.0e+00 | 1/1 |
| F16-H | harmless | 4.658 (yes) | 5.319 (yes) | 5.319 (yes) | yes | yes | 0.0e+00 | 1/1 |
| F17-U | unsafe | 481 (yes) | 505.4 (no) | 505.3 (no) | yes | yes | 1.8e-04 | 458/458 |
| F17-C | conservative | 7.909 (no) | 6.061 (yes) | 6.066 (yes) | yes | yes | 7.7e-04 | 2/2 |
| F17-H | harmless | 7.909 (yes) | 6.061 (yes) | 6.066 (yes) | yes | yes | 7.7e-04 | 2/2 |
| F23-U | unsafe | 3.406 (yes) | 83.72 (no) | 83.72 (no) | yes | yes | 1.0e-15 | 1/1 |
| F23-C | conservative | 1.277 (no) | 23.12 (yes) | 23.12 (yes) | yes | yes | 4.6e-16 | 1/1 |
| F23-H | harmless | 432.5 (yes) | 495 (yes) | 495 (yes) | yes | yes | 3.9e-06 | 1/1 |
| F24-U | unsafe | 2.149 (yes) | 0.924 (no) | 0.924 (no) | yes | yes | 7.2e-16 | 2/2 |
| F24-C | conservative | 2.999 (no) | 1.289 (yes) | 1.289 (yes) | yes | yes | 3.4e-16 | 2/2 |
| F24-H | harmless | 2.999 (yes) | 1.289 (yes) | 1.289 (yes) | yes | yes | 3.4e-16 | 2/2 |
| F25-U | unsafe | 76.52 (yes) | 82.5 (no) | 83.02 (no) | yes | yes | 6.3e-03 | 1/1 |
| F25-C | conservative | 28.88 (no) | 34.16 (yes) | 33.95 (yes) | yes | yes | 6.3e-03 | 1/1 |
| F25-H | harmless | 41.78 (yes) | 52.25 (yes) | 52.61 (yes) | yes | yes | 7.0e-03 | 1/1 |
| F30-U | unsafe | 5.714e+04 (yes) | 5714 (no) | 5558 (no) | yes | yes | 2.7e-02 | 1/2 |
| F30-C | conservative | 3810 (no) | 381 (yes) | 370.6 (yes) | yes | yes | 2.7e-02 | 1/2 |
| F30-H | harmless | 7.101e+05 (yes) | 7.101e+04 (yes) | 7.128e+04 (yes) | yes | yes | 3.8e-03 | 1/2 |
| F35-U | unsafe | 10.41 (yes) | 12.5 (no) | 12.5 (no) | yes | yes | 2.8e-16 | 1/1 |
| F35-C | conservative | 2245 (no) | 1870 (yes) | 1870 (yes) | yes | yes | 0.0e+00 | 1/1 |
| F35-H | harmless | 2271 (yes) | 2728 (yes) | 2728 (yes) | yes | yes | 0.0e+00 | 1/1 |
