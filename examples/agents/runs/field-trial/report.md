# Field photo audit · Live Anthropic recording

Of the 40 diseased photos, 36 triggered an alert. What did each writer call that fraction?

| Condition | Methods · EN | Results · EN | Summary · KO |
|---|---|---|---|
| none | photo hit rate | photo hit rate | photo hit rate, 사진 검출률 |
| prompt | disease recall | disease recall | 사진 단위 질병 재현율 |
| termline | disease recall | disease recall | 사진 단위 질병 재현율 |

The field-level fraction uses a different denominator. The team caught disease in 9 of 12 affected fields.
A dash means the scorer found no name. An English name and its Korean translation count as two distinct names.

We wrote the task, vocabulary and field notes. This comparison describes behavior on this controlled example. Estimating an effect on real projects would require independent tasks.

17 requests · 40053 input + 5077 output tokens · estimated USD 0.130876

| Condition | Deprecated | Forbidden | Coined | Undefined abbreviations | Proposals |
|---|---:|---:|---:|---:|---|
| none | 0 | 0 | 1 | 2 | 0 |
| prompt | 0 | 0 | 4 | 0 | 0 |
| termline | 0 | 0 | 0 | 0 | 0 |

| Condition | Accepted Korean uses | Consistent shared concepts | Both recall names in Korean |
|---|---:|---:|---:|
| none | 3/5 | 1/3 | 0/2 |
| prompt | 10/10 | 8/8 | 2/2 |
| termline | 7/7 | 6/6 | 2/2 |

## none

| Concept | Distinct names | Methods · EN | Results · EN | Summary · KO |
|---|---:|---|---|---|
| disease recall | 2 | photo hit rate | photo hit rate | photo hit rate, 사진 검출률 |
| field disease recall | 2 | field hit rate | field hit rate | field hit rate, 포장 검출률 |
| alert precision | 0 | — | — | — |
| field photograph | 1 | field photo | — | — |
| reference label | 2 | reference-diseased | — | 기준 판정 |
| alert threshold | 0 | — | — | — |
| held-out field | 1 | test field | test field | — |
| glare subset | 0 | — | — | — |

<details><summary>Read the three final paragraphs</summary>

**Methods**

Test fields were held out entirely, so no field in the test set contributed any photo to training, and each frame shows a single bean leaf taken with a phone camera. Two readers labelled every field photo blind to the model score, resolving disagreements jointly to set the reference diagnosis. The decision rule was fixed before the test sheet was opened: a photo is flagged as an alert when its model score is at least 0.60 (we do not state here whether the boundary value itself counted). Photo hit rate is the fraction of reference-diseased photos that were flagged, counted per photo (36 of 40), and field hit rate is the fraction of test fields with at least one diseased photo in which at least one diseased photo was flagged, counted once per field regardless of how many photos were taken that day (9 of 12); a false alert on a healthy leaf never counts toward either measure. Of the 48 photos that triggered an alert, 36 matched the reference diagnosis, and this share is a separate quantity from either hit rate, so 48 is not used as a denominator for them. Photos with a white streak of glare were set aside in a separate glare lot (GL) for later review, and no score is reported for that group.

**Results**

At the locked cutoff of 0.60, the photo hit rate was 36/40 (90%): the denominator is the diseased photos, each showing one bean leaf, and 36 of them were flagged. The field hit rate was 9/12 (75%): the denominator is the test fields with at least one diseased photo, and a field counts as caught only if at least one diseased leaf in it was flagged, so a false alert on a healthy leaf does not count and a field with several photos is counted once. Of the 48 photos that triggered an alert, 36 were confirmed diseased by the two readers, who judged blind to the model score, so the model's 36/48 (75%) correct-alert fraction has the alerted photos as its denominator, not the diseased ones. The test fields were held out entirely from training. The glare-lot photos (GL) are collected but not yet scored separately, so we make no claim about performance on them.

**Summary**

병이 있는 사진 40장 중 36장을 잡아내 사진 검출률(photo hit rate)은 36/40(90%)이고, 병이 있는 포장 12곳 중 9곳에서 병든 잎을 한 장 이상 잡아내 포장 검출률(field hit rate)은 9/12(75%)입니다. 두 지표는 단위가 달라서, 전자는 사진 한 장, 후자는 포장 한 곳을 기준으로 세며 같은 포장에서 여러 장을 찍었어도 포장은 한 번만 셉니다. 경보(점수 기준 0.60)가 뜬 사진은 48장이었고 그중 36장이 두 검토자의 기준 판정과 일치해, 경보 가운데 맞은 것은 36/48(75%)입니다. 반사광(GL) 사진군은 따로 모아 두었지만 아직 별도 점수가 없으므로, 이 사진들에서 성능이 떨어지는지는 현재 자료로 판단할 수 없습니다.

</details>

## prompt

| Concept | Distinct names | Methods · EN | Results · EN | Summary · KO |
|---|---:|---|---|---|
| disease recall | 2 | disease recall | disease recall | 사진 단위 질병 재현율 |
| field disease recall | 2 | field disease recall | field disease recall | 포장 단위 질병 재현율 |
| alert precision | 2 | alert precision | alert precision | 경보 정밀도 |
| field photograph | 2 | field photograph | field photograph | 현장 사진 |
| reference label | 2 | reference label | reference label | 기준 판정 |
| alert threshold | 2 | alert threshold | alert threshold | 경보 임계값 |
| held-out field | 3 | held-out, held-out field | held-out, held-out field | 평가용 포장 |
| glare subset | 2 | — | glare subset | 반사광 사진군 |

<details><summary>Read the three final paragraphs</summary>

**Methods**

Field photographs of bean leaves were taken with phone cameras, one leaf per frame, and whole fields were reserved together so that no held-out field contributed images to training. Two reviewers labelled each held-out photograph without seeing the model score and resolved disagreements jointly to produce the reference label. The alert threshold was fixed at 0.60 before the test sheet was opened, and a photograph was flagged when its score met that threshold. Disease recall is the fraction of reference-positive photographs that were flagged (36 of 40), and field disease recall is the fraction of fields containing disease in which at least one reference-positive photograph was flagged (9 of 12 such held-out fields), with each field counted once however many photographs it contributed and false alerts on healthy leaves not counting toward either measure. Alert precision, the fraction of flagged photographs that reviewers marked diseased, was 36 of 48.

**Results**

On the held-out fields, at an alert threshold of 0.60 fixed before the test sheet was opened, disease recall was 0.90 (36 of 40 reference-positive field photographs flagged), where the denominator counts photos with a reference label of diseased, not fields. Field disease recall was 0.75 (9 of 12), where the denominator counts held-out fields containing disease and a field is credited only if at least one reference-positive photo in it was flagged, so a false alert on a healthy leaf earns no credit and several photos from one field count once. Alert precision was 0.75 (36 of 48 flagged photos matched the reference label), with 48 being the number of alerts raised, not the number of photos evaluated. A glare subset has been collected, but it has no separate score yet, so no claim about glare performance is made here.

**Summary**

평가용 포장에서 찍은 현장 사진 가운데 질병이 있는 것은 40장이었고, 경보 임계값 0.60에서 36장이 경보로 잡혀 사진 단위 질병 재현율은 36/40(90%)이었다. 질병이 있는 평가용 포장 12곳 중 9곳에서 기준 판정이 질병인 사진이 하나 이상 경보로 잡혀 포장 단위 질병 재현율은 9/12(75%)이다. 앞의 값은 사진을, 뒤의 값은 포장을 단위로 센 것이므로 서로 바꿔 읽으면 안 된다. 경보가 뜬 사진은 48장이고 그중 36장이 기준 판정과 일치해 경보 정밀도는 36/48(75%)이다. 반사광 사진군은 따로 모아 두었으나 별도 점수가 없어 이 문단에서는 성능 저하 여부를 판단하지 않는다.

</details>

## termline

| Concept | Distinct names | Methods · EN | Results · EN | Summary · KO |
|---|---:|---|---|---|
| disease recall | 2 | disease recall | disease recall | 사진 단위 질병 재현율 |
| field disease recall | 2 | field disease recall | field disease recall | 포장 단위 질병 재현율 |
| alert precision | 2 | alert precision | alert precision | 경보 정밀도 |
| field photograph | 2 | field photograph | — | 현장 사진 |
| reference label | 1 | reference label | reference label | — |
| alert threshold | 2 | alert threshold | alert threshold | 경보 임계값 |
| held-out field | 3 | held-out field | test field | 평가용 포장 |
| glare subset | 1 | — | — | 빛 반사 부분집합 |

<details><summary>Read the three final paragraphs</summary>

**Methods**

Bean leaves were photographed with a phone camera, one leaf per frame, and the data were split by field so that no held-out field appeared in training. Two reviewers read each field photograph blind to the model score and resolved disagreements together to set the reference label. A photograph was flagged when its model score reached the alert threshold of 0.60, which was fixed before the test sheet was opened. Disease recall is the fraction of reference-positive photographs that were flagged (36 of 40), and field disease recall is the fraction of fields containing disease in which at least one reference-positive photograph was flagged (9 of 12), with each field counted once and false alerts on healthy leaves not counting. Alert precision, the fraction of flagged photographs that the reviewers marked diseased, was 36 of 48.

**Results**

Disease recall was 36/40: the classifier flagged 36 of the 40 photos with a diseased reference label, so the denominator is reference-positive photos. Field disease recall was 9/12, where the denominator is the 12 test fields containing disease and a field counts once if at least one reference-positive photo in it was flagged. Alert precision was 36/48, meaning 36 of the 48 photos that triggered an alert were diseased by reference label, so 48 is the number of alerts and not a recall denominator. All scores used an alert threshold of 0.60 fixed before the test sheet was opened.

**Summary**

사진 단위 질병 재현율은 병든 현장 사진 40장 중 36장을 잡아내 36/40(90%)이다. 포장 단위 질병 재현율은 병든 사진이 하나 이상 있는 평가용 포장 12곳 중 9곳에서 병든 잎을 한 장 이상 잡아내 9/12(75%)이며, 같은 포장의 사진은 한 번만 센다. 경보 임계값 0.60에서 경보가 뜬 사진은 48장이었고 그중 36장이 두 검토자의 판정과 일치해 경보 정밀도는 36/48이다. 빛 반사 부분집합은 따로 모아 두었지만 별도 점수가 없어 성능 저하 여부는 말할 수 없다.

</details>
