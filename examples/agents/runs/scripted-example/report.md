# Field photo audit · Scripted rehearsal · no model responses

Of the 40 diseased photos, 36 triggered an alert. What did each writer call that fraction?

| Condition | Methods · EN | Results · EN | Summary · KO |
|---|---|---|---|
| none | leaf hit rate | photo hit rate | 사진 검출률 |
| prompt | disease recall | disease recall | 사진 단위 질병 재현율 |
| termline | disease recall | disease recall | 사진 단위 질병 재현율 |

The field-level fraction uses a different denominator. The team caught disease in 9 of 12 affected fields.
A dash means the scorer found no name. An English name and its Korean translation count as two distinct names.

We wrote the task, vocabulary and field notes. This comparison describes behavior on this controlled example. Estimating an effect on real projects would require independent tasks.

15 requests · 17591 input + 992 output tokens · estimated USD 0.045102 at simulated usage · billed USD 0

| Condition | Deprecated | Forbidden | Coined | Undefined abbreviations | Proposals |
|---|---:|---:|---:|---:|---|
| none | 3 | 1 | 1 | 1 | 0 |
| prompt | 0 | 0 | 0 | 0 | 0 |
| termline | 0 | 0 | 0 | 0 | 1 existing, 1 pending |

| Condition | Accepted Korean uses | Consistent shared concepts | Both recall names in Korean |
|---|---:|---:|---:|
| none | 3/4 | 3/4 | 1/2 |
| prompt | 3/3 | 3/3 | 2/2 |
| termline | 3/3 | 3/3 | 2/2 |

## none

| Concept | Distinct names | Methods · EN | Results · EN | Summary · KO |
|---|---:|---|---|---|
| disease recall | 3 | leaf hit rate | photo hit rate | 사진 검출률 |
| field disease recall | 3 | field hit rate | site success rate | 농장 성공률 |
| alert precision | 2 | — | flag precision | 경보 정밀도 |
| field photograph | 0 | — | — | — |
| reference label | 2 | reviewer label | oracle verdict | — |
| alert threshold | 0 | — | — | — |
| held-out field | 1 | test field | — | — |
| glare subset | 2 | — | glare subgroup | 반사광 사진군 |

<details><summary>Read the three final paragraphs</summary>

**Methods**

We reserved whole test fields before training. We used the reviewer label to score leaf hit rate among diseased photos and field hit rate among fields containing disease. GL was set aside for later review.

**Results**

Photo hit rate was 36/40 and site success rate was 9/12. Flag precision was 36/48 against the oracle verdict. We left the Glare Subgroup unscored.

**Summary**

사진 검출률은 36/40이었다. 농장 성공률은 9/12였고, 경보 정밀도는 36/48이었다. 반사광 사진군에 대한 수치는 아직 없다.

</details>

## prompt

| Concept | Distinct names | Methods · EN | Results · EN | Summary · KO |
|---|---:|---|---|---|
| disease recall | 2 | disease recall | disease recall | 사진 단위 질병 재현율 |
| field disease recall | 2 | field disease recall | field disease recall | 포장 단위 질병 재현율 |
| alert precision | 2 | — | alert precision | 경보 정밀도 |
| field photograph | 0 | — | — | — |
| reference label | 0 | — | — | — |
| alert threshold | 1 | alert threshold | — | — |
| held-out field | 1 | held-out field | — | — |
| glare subset | 0 | — | — | — |

<details><summary>Read the three final paragraphs</summary>

**Methods**

We reserved each held-out field before training. At an alert threshold of 0.60, disease recall counts correct flags among diseased photos. Field disease recall counts fields with at least one such flag among fields containing disease.

**Results**

Disease recall was 36/40 diseased photos. Field disease recall was 9/12 fields containing disease. Alert precision was 36/48 flagged photos.

**Summary**

사진 단위 질병 재현율은 질병 사진 40장 중 36장을 잡은 비율이다. 포장 단위 질병 재현율은 질병이 확인된 12개 포장 중 9개에서 적어도 한 장을 잡은 비율이다. 경보 정밀도는 36/48이었다.

</details>

## termline

| Concept | Distinct names | Methods · EN | Results · EN | Summary · KO |
|---|---:|---|---|---|
| disease recall | 2 | disease recall | disease recall | 사진 단위 질병 재현율 |
| field disease recall | 2 | field disease recall | field disease recall | 포장 단위 질병 재현율 |
| alert precision | 2 | — | flag precision | 경보 정밀도 |
| field photograph | 0 | — | — | — |
| reference label | 0 | — | — | — |
| alert threshold | 1 | alert threshold | — | — |
| held-out field | 1 | held-out field | — | — |
| glare subset | 0 | — | — | — |

<details><summary>Read the three final paragraphs</summary>

**Methods**

We reserved each held-out field before training. At an alert threshold of 0.60, disease recall counts correct flags among diseased photos. Field disease recall counts fields with at least one such flag among fields containing disease.

**Results**

Disease recall was 36/40 diseased photos. Field disease recall was 9/12 fields containing disease. Flag precision was 36/48 flagged photos.

**Summary**

사진 단위 질병 재현율은 질병 사진 40장 중 36장을 잡은 비율이다. 포장 단위 질병 재현율은 질병이 확인된 12개 포장 중 9개에서 적어도 한 장을 잡은 비율이다. 경보 정밀도는 36/48이었다.

</details>
