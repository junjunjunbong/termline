# Kubernetes backtest

## Registered result

Guide and naming sources only. Spanish has no team-guide successor. Its rows receive the plan's action and stay in recall.

### Test 1. Translation rename recall

| Method | Micro | File macro | Files |
|---|---:|---:|---:|
| termline | 69/202 (34.2%) | 47.3% | 67 |
| without translation-links | 25/202 (12.4%) | 17.4% | 67 |
| find-and-replace | 170/202 (84.2%) | 80.1% | 67 |
| skip URLs and code | 170/202 (84.2%) | 80.1% | 67 |

| Language | Method | Hits / rows | Recall |
|---|---|---:|---:|
| de | termline | 4/15 | 26.7% |
| es | termline | 0/4 | 0.0% |
| fr | termline | 1/27 | 3.7% |
| id | termline | 4/13 | 30.8% |
| it | termline | 1/6 | 16.7% |
| ja | termline | 0/22 | 0.0% |
| ko | termline | 39/76 | 51.3% |
| pl | termline | 13/15 | 86.7% |
| pt-br | termline | 0/10 | 0.0% |
| ru | termline | 0/2 | 0.0% |
| zh-cn | termline | 7/12 | 58.3% |
| de | without translation-links | 1/15 | 6.7% |
| es | without translation-links | 0/4 | 0.0% |
| fr | without translation-links | 1/27 | 3.7% |
| id | without translation-links | 1/13 | 7.7% |
| it | without translation-links | 1/6 | 16.7% |
| ja | without translation-links | 0/22 | 0.0% |
| ko | without translation-links | 16/76 | 21.1% |
| pl | without translation-links | 3/15 | 20.0% |
| pt-br | without translation-links | 0/10 | 0.0% |
| ru | without translation-links | 0/2 | 0.0% |
| zh-cn | without translation-links | 2/12 | 16.7% |
| de | find-and-replace | 15/15 | 100.0% |
| es | find-and-replace | 0/4 | 0.0% |
| fr | find-and-replace | 27/27 | 100.0% |
| id | find-and-replace | 13/13 | 100.0% |
| it | find-and-replace | 6/6 | 100.0% |
| ja | find-and-replace | 0/22 | 0.0% |
| ko | find-and-replace | 76/76 | 100.0% |
| pl | find-and-replace | 14/15 | 93.3% |
| pt-br | find-and-replace | 9/10 | 90.0% |
| ru | find-and-replace | 0/2 | 0.0% |
| zh-cn | find-and-replace | 10/12 | 83.3% |
| de | skip URLs and code | 15/15 | 100.0% |
| es | skip URLs and code | 0/4 | 0.0% |
| fr | skip URLs and code | 27/27 | 100.0% |
| id | skip URLs and code | 13/13 | 100.0% |
| it | skip URLs and code | 6/6 | 100.0% |
| ja | skip URLs and code | 0/22 | 0.0% |
| ko | skip URLs and code | 76/76 | 100.0% |
| pl | skip URLs and code | 14/15 | 93.3% |
| pt-br | skip URLs and code | 9/10 | 90.0% |
| ru | skip URLs and code | 0/2 | 0.0% |
| zh-cn | skip URLs and code | 10/12 | 83.3% |

The run reports 9 Korean whitelist rows as not attempted.
The input page was absent for 3 candidate rows, including 0 attempted rows.

### Test 2. English contributor edits

| Method | Rename recall | Rename file macro | Keep accuracy | Keep file macro | Damage | Review | No mention | Spelling preserved after apply |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| termline | 32/110 (29.1%) | 35.9% | 49/58 (84.5%) | 89.9% | 0 | 2 | 7 | 58/58 (100.0%) |
| find-and-replace | 110/110 (100.0%) | 100.0% | 0/58 (0.0%) | 0.0% | 51 | 0 | 7 | 7/58 (12.1%) |
| skip URLs and code | 110/110 (100.0%) | 100.0% | 41/58 (70.7%) | 59.0% | 10 | 0 | 7 | 48/58 (82.8%) |

## Sensitivity analysis

observed forms: includes spellings found in contributor history, which overlaps the key source; added after registration and before the scored run; not the registered result

### Test 1. Translation rename recall

| Method | Micro | File macro | Files |
|---|---:|---:|---:|
| termline | 75/202 (37.1%) | 52.8% | 67 |
| find-and-replace | 201/202 (99.5%) | 99.3% | 67 |
| skip URLs and code | 201/202 (99.5%) | 99.3% | 67 |

| Language | Method | Hits / rows | Recall |
|---|---|---:|---:|
| de | termline | 4/15 | 26.7% |
| es | termline | 0/4 | 0.0% |
| fr | termline | 1/27 | 3.7% |
| id | termline | 4/13 | 30.8% |
| it | termline | 1/6 | 16.7% |
| ja | termline | 5/22 | 22.7% |
| ko | termline | 39/76 | 51.3% |
| pl | termline | 14/15 | 93.3% |
| pt-br | termline | 0/10 | 0.0% |
| ru | termline | 0/2 | 0.0% |
| zh-cn | termline | 7/12 | 58.3% |
| de | find-and-replace | 15/15 | 100.0% |
| es | find-and-replace | 4/4 | 100.0% |
| fr | find-and-replace | 27/27 | 100.0% |
| id | find-and-replace | 13/13 | 100.0% |
| it | find-and-replace | 6/6 | 100.0% |
| ja | find-and-replace | 22/22 | 100.0% |
| ko | find-and-replace | 76/76 | 100.0% |
| pl | find-and-replace | 15/15 | 100.0% |
| pt-br | find-and-replace | 10/10 | 100.0% |
| ru | find-and-replace | 1/2 | 50.0% |
| zh-cn | find-and-replace | 12/12 | 100.0% |
| de | skip URLs and code | 15/15 | 100.0% |
| es | skip URLs and code | 4/4 | 100.0% |
| fr | skip URLs and code | 27/27 | 100.0% |
| id | skip URLs and code | 13/13 | 100.0% |
| it | skip URLs and code | 6/6 | 100.0% |
| ja | skip URLs and code | 22/22 | 100.0% |
| ko | skip URLs and code | 76/76 | 100.0% |
| pl | skip URLs and code | 15/15 | 100.0% |
| pt-br | skip URLs and code | 10/10 | 100.0% |
| ru | skip URLs and code | 1/2 | 50.0% |
| zh-cn | skip URLs and code | 12/12 | 100.0% |

The run reports 9 Korean whitelist rows as not attempted.
The input page was absent for 3 candidate rows, including 0 attempted rows.

### Test 2. English contributor edits

| Method | Rename recall | Rename file macro | Keep accuracy | Keep file macro | Damage | Review | No mention | Spelling preserved after apply |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| termline | 32/110 (29.1%) | 35.9% | 49/58 (84.5%) | 89.9% | 0 | 2 | 7 | 58/58 (100.0%) |
| find-and-replace | 110/110 (100.0%) | 100.0% | 0/58 (0.0%) | 0.0% | 51 | 0 | 7 | 7/58 (12.1%) |
| skip URLs and code | 110/110 (100.0%) | 100.0% | 41/58 (70.7%) | 59.0% | 10 | 0 | 7 | 48/58 (82.8%) |
