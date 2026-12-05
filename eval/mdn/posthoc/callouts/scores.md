After-the-fact result under [Amendment 1](../../PROTOCOL.md#amendment-1-2026-12-06-after-the-fact).

Each pair reads **registered → after the fact**.

# MDN Web Docs backtest

## Translation rename recall

| Method | Hits / rows | File macro | By language | Actions on scored lines |
|---|---:|---:|---|---|
| termline | 0/7 (0.0%) → 0/7 (0.0%) | 0.0% → 0.0% | ja 0/5, zh-cn 0/2 → ja 0/5, zh-cn 0/2 | 1 keep, 4 no mention, 2 review → 1 keep + review, 4 no mention, 2 review |
| without translation-links | 0/7 (0.0%) → 0/7 (0.0%) | 0.0% → 0.0% | ja 0/5, zh-cn 0/2 → ja 0/5, zh-cn 0/2 | 1 keep, 4 no mention, 2 review → 1 keep + review, 4 no mention, 2 review |
| find-and-replace | 3/7 (42.9%) → 3/7 (42.9%) | 75.0% → 75.0% | ja 1/5, zh-cn 2/2 → ja 1/5, zh-cn 2/2 | 4 no mention, 3 rename → 4 no mention, 3 rename |
| skip URLs and code | 3/7 (42.9%) → 3/7 (42.9%) | 75.0% → 75.0% | ja 1/5, zh-cn 2/2 → ja 1/5, zh-cn 2/2 | 4 no mention, 3 rename → 4 no mention, 3 rename |

The input page was absent for 0 translation candidates, including 0 published rows.

## English contributor edits

| Method | Rename hits / rows | Rename file macro | Actions on rename lines | Keep hits / positions | Keep file macro | Damage | Review | No mention | Spelling preserved |
|---|---:|---:|---|---:|---:|---:|---:|---:|---:|
| termline | 105/108 (97.2%) → 107/108 (99.1%) | 98.3% → 99.3% | 3 keep, 20 keep + rename, 85 rename → 1 keep, 21 keep + rename, 86 rename | 15/81 (18.5%) → 15/81 (18.5%) | 19.3% → 19.3% | 3 → 3 | 0 → 0 | 63 → 63 | 78/81 (96.3%) → 78/81 (96.3%) |
| find-and-replace | 107/108 (99.1%) → 107/108 (99.1%) | 99.3% → 99.3% | 1 no mention, 107 rename → 1 no mention, 107 rename | 0/81 (0.0%) → 0/81 (0.0%) | 0.0% → 0.0% | 18 → 18 | 0 → 0 | 63 → 63 | 63/81 (77.8%) → 63/81 (77.8%) |
| skip URLs and code | 107/108 (99.1%) → 107/108 (99.1%) | 99.3% → 99.3% | 1 no mention, 107 rename → 1 no mention, 107 rename | 3/81 (3.7%) → 3/81 (3.7%) | 9.1% → 9.1% | 15 → 15 | 0 → 0 | 63 → 63 | 66/81 (81.5%) → 66/81 (81.5%) |

## Literal changes outside recall

| Revision | Page | Line | Former spelling | Termline action by column |
|---|---|---:|---|---|
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/glossary/forbidden_header_name/index.md | 27 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/api/credentialscontainer/get/index.md | 114 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/api/credentialscontainer/get/index.md | 115 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/api/document/domain/index.md | 120 | Feature-Policy | 21 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/api/document/domain/index.md | 121 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/api/document/featurepolicy/index.md | 9 | Feature-Policy | 5 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/api/document/pictureinpictureenabled/index.md | 26 | Feature-Policy | 17 (keep), 62 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/api/featurepolicy/allowedfeatures/index.md | 9 | Feature-Policy | 5 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/api/featurepolicy/allowedfeatures/index.md | 47 | Feature Policy | 19 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/api/featurepolicy/features/index.md | 39 | Feature Policy | 39 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/api/featurepolicy/getallowlistforfeature/index.md | 8 | Feature-Policy | 5 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/api/featurepolicy/index.md | 8 | Feature-Policy | 5 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/api/featurepolicy/index.md | 45 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/api/htmliframeelement/featurepolicy/index.md | 8 | Feature-Policy | 5 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/api/mediadevices/getusermedia/index.md | 338 | Feature-Policy | 1 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/api/mediadevices/getusermedia/index.md | 345 | Feature-Policy | 1 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/api/navigator/canshare/index.md | 25 | Feature-Policy | 76 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/api/navigator/getbattery/index.md | 24 | Feature-Policy | 88 (keep), 131 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/api/navigator/getbattery/index.md | 89 | Feature-Policy | 4 (keep), 34 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/api/navigator/share/index.md | 120 | Feature-Policy | 98 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/api/picture-in-picture_api/index.md | 57 | Feature-Policy | 268 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/api/reporting_api/index.md | 17 | Feature-Policy | 214 (keep), 259 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/api/reporting_api/index.md | 24 | Feature-Policy | 4 (keep), 49 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/api/reporting_api/index.md | 134 | Feature-Policy | 5 (keep), 51 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/api/screen_capture_api/using_screen_capture/index.md | 331 | Feature-Policy | 1 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/api/sensor_apis/index.md | 112 | Feature-Policy | 176 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/api/web_share_api/index.md | 40 | Feature-Policy | 76 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/api/webxr_device_api/index.md | 50 | Feature-Policy | 4 (keep), 74 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/api/xrsystem/requestsession/index.md | 124 | Feature-Policy | 171 (keep), 244 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/feature_policy/index.md | 5 | Feature Policy | 5 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/feature_policy/index.md | 6 | Feature-Policy | 5 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/feature_policy/index.md | 16 | Feature-Policy | 30 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/feature_policy/index.md | 23 | Feature-Policy | 34 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/feature_policy/index.md | 53 | Feature-Policy | 21 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/feature_policy/index.md | 99 | Feature-Policy | 72 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/feature_policy/index.md | 136 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/accelerometer/index.md | 2 | Feature-Policy | 9 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/accelerometer/index.md | 3 | Feature-Policy | 24 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/accelerometer/index.md | 7 | Feature Policy | 5 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/accelerometer/index.md | 11 | Feature-Policy | 30 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/accelerometer/index.md | 16 | Feature-Policy | 24 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/accelerometer/index.md | 21 | Feature-Policy | 1 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/accelerometer/index.md | 25 | Feature-Policy | 65 (keep), 111 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/accelerometer/index.md | 41 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/ambient-light-sensor/index.md | 2 | Feature-Policy | 9 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/ambient-light-sensor/index.md | 3 | Feature-Policy | 24 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/ambient-light-sensor/index.md | 6 | Feature Policy | 5 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/ambient-light-sensor/index.md | 9 | Feature-Policy | 30 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/ambient-light-sensor/index.md | 14 | Feature-Policy | 24 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/ambient-light-sensor/index.md | 19 | Feature-Policy | 1 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/ambient-light-sensor/index.md | 23 | Feature-Policy | 65 (keep), 111 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/ambient-light-sensor/index.md | 39 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/autoplay/index.md | 2 | Feature-Policy | 9 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/autoplay/index.md | 3 | Feature-Policy | 24 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/autoplay/index.md | 6 | Feature Policy | 5 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/autoplay/index.md | 7 | Feature-Policy | 5 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/autoplay/index.md | 12 | Feature-Policy | 30 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/autoplay/index.md | 17 | Feature-Policy | 24 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/autoplay/index.md | 30 | Feature-Policy | 1 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/autoplay/index.md | 34 | Feature-Policy | 65 (keep), 111 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/autoplay/index.md | 51 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/battery/index.md | 2 | Feature-Policy | 9 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/battery/index.md | 3 | Feature-Policy | 24 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/battery/index.md | 6 | Feature Policy | 5 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/battery/index.md | 9 | Feature-Policy | 30 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/battery/index.md | 14 | Feature-Policy | 24 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/battery/index.md | 19 | Feature-Policy | 1 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/battery/index.md | 23 | Feature-Policy | 65 (keep), 111 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/battery/index.md | 39 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/camera/index.md | 2 | Feature-Policy | 9 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/camera/index.md | 3 | Feature-Policy | 24 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/camera/index.md | 6 | Feature Policy | 5 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/camera/index.md | 7 | Feature-Policy | 5 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/camera/index.md | 11 | Feature-Policy | 30 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/camera/index.md | 16 | Feature-Policy | 24 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/camera/index.md | 25 | Feature-Policy | 1 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/camera/index.md | 29 | Feature-Policy | 65 (keep), 111 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/camera/index.md | 45 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/display-capture/index.md | 2 | Feature-Policy | 9 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/display-capture/index.md | 3 | Feature-Policy | 24 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/display-capture/index.md | 6 | Feature Policy | 5 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/display-capture/index.md | 10 | Feature-Policy | 30 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/display-capture/index.md | 15 | Feature-Policy | 24 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/display-capture/index.md | 22 | Feature-Policy | 1 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/display-capture/index.md | 26 | Feature-Policy | 65 (keep), 111 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/display-capture/index.md | 42 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/document-domain/index.md | 2 | Feature-Policy | 9 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/document-domain/index.md | 3 | Feature-Policy | 24 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/document-domain/index.md | 7 | Feature Policy | 5 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/document-domain/index.md | 8 | Feature-Policy | 5 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/document-domain/index.md | 13 | Feature-Policy | 30 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/document-domain/index.md | 18 | Feature-Policy | 24 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/document-domain/index.md | 27 | Feature-Policy | 1 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/document-domain/index.md | 31 | Feature-Policy | 65 (keep), 111 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/document-domain/index.md | 47 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/encrypted-media/index.md | 2 | Feature-Policy | 9 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/encrypted-media/index.md | 3 | Feature-Policy | 24 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/encrypted-media/index.md | 7 | Feature Policy | 5 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/encrypted-media/index.md | 8 | Feature-Policy | 5 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/encrypted-media/index.md | 12 | Feature-Policy | 30 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/encrypted-media/index.md | 17 | Feature-Policy | 24 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/encrypted-media/index.md | 22 | Feature-Policy | 1 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/encrypted-media/index.md | 26 | Feature-Policy | 65 (keep), 111 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/encrypted-media/index.md | 42 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/fullscreen/index.md | 2 | Feature-Policy | 9 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/fullscreen/index.md | 3 | Feature-Policy | 24 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/fullscreen/index.md | 5 | Feature Policy | 5 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/fullscreen/index.md | 6 | Feature-Policy | 5 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/fullscreen/index.md | 10 | Feature-Policy | 30 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/fullscreen/index.md | 15 | Feature-Policy | 24 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/fullscreen/index.md | 24 | Feature-Policy | 1 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/fullscreen/index.md | 28 | Feature-Policy | 65 (keep), 111 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/fullscreen/index.md | 41 | Feature-Policy | 1 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/fullscreen/index.md | 49 | Feature-Policy | 1 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/fullscreen/index.md | 70 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/gamepad/index.md | 2 | Feature-Policy | 9 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/gamepad/index.md | 3 | Feature-Policy | 24 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/gamepad/index.md | 5 | Feature Policy | 5 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/gamepad/index.md | 10 | Feature-Policy | 30 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/gamepad/index.md | 15 | Feature-Policy | 24 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/gamepad/index.md | 22 | Feature-Policy | 1 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/gamepad/index.md | 26 | Feature-Policy | 65 (keep), 111 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/gamepad/index.md | 40 | Feature-Policy | 1 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/gamepad/index.md | 49 | Feature-Policy | 1 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/gamepad/index.md | 70 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/geolocation/index.md | 2 | Feature-Policy | 9 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/geolocation/index.md | 3 | Feature-Policy | 24 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/geolocation/index.md | 5 | Feature Policy | 5 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/geolocation/index.md | 9 | Feature-Policy | 30 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/geolocation/index.md | 14 | Feature-Policy | 24 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/geolocation/index.md | 29 | Feature-Policy | 1 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/geolocation/index.md | 33 | Feature-Policy | 65 (keep), 111 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/geolocation/index.md | 48 | Feature-Policy | 1 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/geolocation/index.md | 58 | Feature-Policy | 1 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/geolocation/index.md | 81 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/gyroscope/index.md | 2 | Feature-Policy | 9 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/gyroscope/index.md | 3 | Feature-Policy | 24 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/gyroscope/index.md | 5 | Feature Policy | 5 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/gyroscope/index.md | 10 | Feature-Policy | 30 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/gyroscope/index.md | 15 | Feature-Policy | 24 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/gyroscope/index.md | 20 | Feature-Policy | 1 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/gyroscope/index.md | 24 | Feature-Policy | 65 (keep), 111 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/gyroscope/index.md | 40 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/index.md | 2 | Feature-Policy | 8 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/index.md | 3 | Feature-Policy | 24 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/index.md | 6 | Feature-Policy | 5 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/index.md | 13 | Feature-Policy | 30 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/index.md | 20 | Feature-Policy | 13 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/index.md | 40 | Feature-Policy | 1 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/index.md | 64 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/index.md | 66 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/index.md | 68 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/index.md | 70 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/index.md | 72 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/index.md | 74 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/index.md | 76 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/index.md | 78 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/index.md | 80 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/index.md | 82 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/index.md | 84 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/index.md | 86 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/index.md | 89 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/index.md | 91 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/index.md | 97 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/index.md | 99 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/index.md | 101 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/index.md | 107 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/index.md | 109 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/index.md | 111 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/index.md | 113 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/index.md | 121 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/index.md | 123 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/index.md | 125 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/index.md | 127 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/index.md | 135 | Feature-Policy | 1 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/magnetometer/index.md | 2 | Feature-Policy | 9 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/magnetometer/index.md | 3 | Feature-Policy | 24 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/magnetometer/index.md | 6 | Feature-Policy | 5 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/magnetometer/index.md | 11 | Feature-Policy | 30 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/magnetometer/index.md | 16 | Feature-Policy | 24 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/magnetometer/index.md | 21 | Feature-Policy | 1 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/magnetometer/index.md | 25 | Feature-Policy | 65 (keep), 111 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/magnetometer/index.md | 41 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/microphone/index.md | 2 | Feature-Policy | 9 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/microphone/index.md | 3 | Feature-Policy | 24 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/microphone/index.md | 5 | Feature Policy | 5 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/microphone/index.md | 6 | Feature-Policy | 5 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/microphone/index.md | 10 | Feature-Policy | 30 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/microphone/index.md | 15 | Feature-Policy | 24 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/microphone/index.md | 24 | Feature-Policy | 1 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/microphone/index.md | 28 | Feature-Policy | 65 (keep), 111 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/microphone/index.md | 44 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/midi/index.md | 2 | Feature-Policy | 9 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/midi/index.md | 3 | Feature-Policy | 24 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/midi/index.md | 6 | Feature Policy | 5 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/midi/index.md | 7 | Feature-Policy | 5 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/midi/index.md | 12 | Feature-Policy | 30 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/midi/index.md | 17 | Feature-Policy | 24 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/midi/index.md | 22 | Feature-Policy | 1 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/midi/index.md | 26 | Feature-Policy | 65 (keep), 111 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/midi/index.md | 42 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/payment/index.md | 2 | Feature-Policy | 9 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/payment/index.md | 3 | Feature-Policy | 24 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/payment/index.md | 6 | Feature Policy | 5 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/payment/index.md | 7 | Feature-Policy | 5 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/payment/index.md | 13 | Feature-Policy | 30 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/payment/index.md | 18 | Feature-Policy | 24 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/payment/index.md | 23 | Feature-Policy | 1 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/payment/index.md | 27 | Feature-Policy | 65 (keep), 111 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/payment/index.md | 43 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/picture-in-picture/index.md | 2 | Feature-Policy | 9 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/picture-in-picture/index.md | 3 | Feature-Policy | 24 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/picture-in-picture/index.md | 6 | Feature-Policy | 5 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/picture-in-picture/index.md | 11 | Feature-Policy | 30 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/picture-in-picture/index.md | 16 | Feature-Policy | 24 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/picture-in-picture/index.md | 21 | Feature-Policy | 1 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/picture-in-picture/index.md | 25 | Feature-Policy | 65 (keep), 111 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/picture-in-picture/index.md | 41 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/publickey-credentials-get/index.md | 2 | Feature-Policy | 9 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/publickey-credentials-get/index.md | 3 | Feature-Policy | 24 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/publickey-credentials-get/index.md | 6 | Feature-Policy | 5 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/publickey-credentials-get/index.md | 11 | Feature-Policy | 30 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/publickey-credentials-get/index.md | 16 | Feature-Policy | 24 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/publickey-credentials-get/index.md | 23 | Feature-Policy | 1 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/publickey-credentials-get/index.md | 27 | Feature-Policy | 65 (keep), 111 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/publickey-credentials-get/index.md | 43 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/screen-wake-lock/index.md | 2 | Feature-Policy | 9 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/screen-wake-lock/index.md | 3 | Feature-Policy | 24 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/screen-wake-lock/index.md | 6 | Feature Policy | 5 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/screen-wake-lock/index.md | 7 | Feature-Policy | 5 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/screen-wake-lock/index.md | 12 | Feature-Policy | 30 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/screen-wake-lock/index.md | 17 | Feature-Policy | 24 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/screen-wake-lock/index.md | 24 | Feature-Policy | 1 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/screen-wake-lock/index.md | 28 | Feature-Policy | 65 (keep), 111 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/screen-wake-lock/index.md | 45 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/speaker-selection/index.md | 2 | Feature-Policy | 9 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/speaker-selection/index.md | 3 | Feature-Policy | 24 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/speaker-selection/index.md | 5 | Feature Policy | 5 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/speaker-selection/index.md | 6 | Feature-Policy | 5 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/speaker-selection/index.md | 11 | Feature-Policy | 30 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/speaker-selection/index.md | 16 | Feature-Policy | 24 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/speaker-selection/index.md | 27 | Feature-Policy | 1 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/speaker-selection/index.md | 31 | Feature-Policy | 65 (keep), 111 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/speaker-selection/index.md | 47 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/usb/index.md | 2 | Feature-Policy | 9 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/usb/index.md | 3 | Feature-Policy | 24 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/usb/index.md | 6 | Feature-Policy | 5 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/usb/index.md | 12 | Feature-Policy | 30 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/usb/index.md | 17 | Feature-Policy | 24 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/usb/index.md | 22 | Feature-Policy | 1 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/usb/index.md | 26 | Feature-Policy | 65 (keep), 111 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/usb/index.md | 42 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/web-share/index.md | 2 | Feature-Policy | 9 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/web-share/index.md | 3 | Feature-Policy | 24 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/web-share/index.md | 5 | Feature-Policy | 5 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/web-share/index.md | 9 | Feature-Policy | 30 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/web-share/index.md | 14 | Feature-Policy | 24 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/web-share/index.md | 19 | Feature-Policy | 1 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/web-share/index.md | 23 | Feature-Policy | 65 (keep), 111 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/web-share/index.md | 41 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/xr-spatial-tracking/index.md | 2 | Feature-Policy | 9 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/xr-spatial-tracking/index.md | 3 | Feature-Policy | 24 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/xr-spatial-tracking/index.md | 6 | Feature Policy | 5 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/xr-spatial-tracking/index.md | 7 | Feature-Policy | 5 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/xr-spatial-tracking/index.md | 12 | Feature-Policy | 30 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/xr-spatial-tracking/index.md | 17 | Feature-Policy | 24 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/xr-spatial-tracking/index.md | 22 | Feature-Policy | 1 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/xr-spatial-tracking/index.md | 26 | Feature-Policy | 65 (keep), 111 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/feature-policy/xr-spatial-tracking/index.md | 44 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/http/headers/index.md | 291 | Feature-Policy | 17 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/media/autoplay_guide/index.md | 206 | Feature-Policy | 26 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/media/autoplay_guide/index.md | 209 | Feature-Policy | 1 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/media/autoplay_guide/index.md | 220 | Feature-Policy | 110 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/media/autoplay_guide/index.md | 223 | Feature-Policy | 1 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/media/autoplay_guide/index.md | 234 | Feature-Policy | 6 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/media/autoplay_guide/index.md | 237 | Feature-Policy | 1 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/media/autoplay_guide/index.md | 256 | Feature-Policy | 1 (keep) |
| 73425a9a49afe00f5f55aeb8135089a47356d496 | files/en-us/web/security/same-origin_policy/index.md | 77 | Feature-Policy | 191 (keep), 225 (keep), 271 (keep) |
| 2f3d00586129f591fea80a3cc7cfaeac5fc0fd81 | files/ja/web/http/headers/feature-policy/accelerometer/index.md | 3 | Feature-Policy | 24 (keep) |
| 2f3d00586129f591fea80a3cc7cfaeac5fc0fd81 | files/ja/web/http/headers/feature-policy/ambient-light-sensor/index.md | 3 | Feature-Policy | 24 (keep) |
| 2f3d00586129f591fea80a3cc7cfaeac5fc0fd81 | files/ja/web/http/headers/feature-policy/autoplay/index.md | 3 | Feature-Policy | 24 (keep) |
| 2f3d00586129f591fea80a3cc7cfaeac5fc0fd81 | files/ja/web/http/headers/feature-policy/battery/index.md | 3 | Feature-Policy | 24 (keep) |
| 2f3d00586129f591fea80a3cc7cfaeac5fc0fd81 | files/ja/web/http/headers/feature-policy/camera/index.md | 3 | Feature-Policy | 24 (keep) |
| 2f3d00586129f591fea80a3cc7cfaeac5fc0fd81 | files/ja/web/http/headers/feature-policy/display-capture/index.md | 3 | Feature-Policy | 24 (keep) |
| 2f3d00586129f591fea80a3cc7cfaeac5fc0fd81 | files/ja/web/http/headers/feature-policy/document-domain/index.md | 3 | Feature-Policy | 24 (keep) |
| 2f3d00586129f591fea80a3cc7cfaeac5fc0fd81 | files/ja/web/http/headers/feature-policy/encrypted-media/index.md | 3 | Feature-Policy | 24 (keep) |
| 2f3d00586129f591fea80a3cc7cfaeac5fc0fd81 | files/ja/web/http/headers/feature-policy/fullscreen/index.md | 3 | Feature-Policy | 24 (keep) |
| 2f3d00586129f591fea80a3cc7cfaeac5fc0fd81 | files/ja/web/http/headers/feature-policy/geolocation/index.md | 3 | Feature-Policy | 24 (keep) |
| 2f3d00586129f591fea80a3cc7cfaeac5fc0fd81 | files/ja/web/http/headers/feature-policy/index.md | 3 | Feature-Policy | 24 (keep) |
| 2f3d00586129f591fea80a3cc7cfaeac5fc0fd81 | files/ja/web/http/headers/feature-policy/microphone/index.md | 3 | Feature-Policy | 24 (keep) |
| 2f3d00586129f591fea80a3cc7cfaeac5fc0fd81 | files/ja/web/http/headers/feature-policy/midi/index.md | 3 | Feature-Policy | 24 (keep) |
| 2f3d00586129f591fea80a3cc7cfaeac5fc0fd81 | files/ja/web/http/headers/feature-policy/payment/index.md | 3 | Feature-Policy | 24 (keep) |
| 2f3d00586129f591fea80a3cc7cfaeac5fc0fd81 | files/ja/web/http/headers/feature-policy/screen-wake-lock/index.md | 3 | Feature-Policy | 24 (keep) |
| 2f3d00586129f591fea80a3cc7cfaeac5fc0fd81 | files/ja/web/http/headers/feature-policy/web-share/index.md | 3 | Feature-Policy | 24 (keep) |
| 2f3d00586129f591fea80a3cc7cfaeac5fc0fd81 | files/ja/web/http/headers/feature-policy/xr-spatial-tracking/index.md | 3 | Feature-Policy | 24 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/glossary/forbidden_header_name/index.md | 22 | Feature-Policy | 17 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/api/accelerometer/index.md | 12 | Feature-Policy | 204 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/api/document/domain/index.md | 33 | Feature-Policy | 25 (keep), 92 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/api/document/pictureinpictureenabled/index.md | 10 | Feature-Policy | 5 (keep), 50 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/api/picture-in-picture_api/index.md | 43 | Feature-Policy | 109 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/api/screen_capture_api/index.md | 75 | Feature-Policy | 106 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/api/screen_capture_api/using_screen_capture/index.md | 324 | Feature-Policy | 182 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/api/screen_capture_api/using_screen_capture/index.md | 329 | Feature-Policy | 1 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/api/sensor_apis/index.md | 64 | Feature-Policy | 92 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/api/xmlhttprequest/index.md | 150 | Feature-Policy | 8 (keep), 40 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/http/feature_policy/index.md | 39 | Feature-Policy | 17 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/http/feature_policy/index.md | 115 | Feature-Policy | 17 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/http/headers/feature-policy/autoplay/index.md | 2 | Feature-Policy | 9 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/http/headers/feature-policy/autoplay/index.md | 3 | Feature-Policy | 24 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/http/headers/feature-policy/autoplay/index.md | 8 | Feature-Policy | 24 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/http/headers/feature-policy/autoplay/index.md | 15 | Feature-Policy | 1 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/http/headers/feature-policy/autoplay/index.md | 19 | Feature-Policy | 33 (keep), 79 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/http/headers/feature-policy/autoplay/index.md | 35 | Feature-Policy | 17 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/http/headers/feature-policy/camera/index.md | 2 | Feature-Policy | 9 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/http/headers/feature-policy/camera/index.md | 3 | Feature-Policy | 24 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/http/headers/feature-policy/camera/index.md | 8 | Feature-Policy | 20 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/http/headers/feature-policy/camera/index.md | 13 | Feature-Policy | 1 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/http/headers/feature-policy/camera/index.md | 17 | Feature-Policy | 33 (keep), 79 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/http/headers/feature-policy/camera/index.md | 33 | Feature-Policy | 17 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/http/headers/feature-policy/index.md | 2 | Feature-Policy | 8 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/http/headers/feature-policy/index.md | 3 | Feature-Policy | 24 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/http/headers/feature-policy/index.md | 6 | Feature-Policy | 38 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/http/headers/feature-policy/index.md | 17 | Feature-Policy | 1 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/http/headers/feature-policy/index.md | 43 | Feature-Policy | 17 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/http/headers/feature-policy/index.md | 45 | Feature-Policy | 17 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/http/headers/feature-policy/index.md | 47 | Feature-Policy | 17 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/http/headers/feature-policy/index.md | 49 | Feature-Policy | 17 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/http/headers/feature-policy/index.md | 51 | Feature-Policy | 17 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/http/headers/feature-policy/index.md | 53 | Feature-Policy | 17 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/http/headers/feature-policy/index.md | 55 | Feature-Policy | 17 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/http/headers/feature-policy/index.md | 57 | Feature-Policy | 17 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/http/headers/feature-policy/index.md | 59 | Feature-Policy | 17 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/http/headers/feature-policy/index.md | 61 | Feature-Policy | 17 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/http/headers/feature-policy/index.md | 69 | Feature-Policy | 1 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/http/headers/feature-policy/index.md | 86 | Feature-Policy | 4 (keep), 104 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/http/headers/feature-policy/picture-in-picture/index.md | 2 | Feature-Policy | 9 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/http/headers/feature-policy/picture-in-picture/index.md | 3 | Feature-Policy | 24 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/http/headers/feature-policy/picture-in-picture/index.md | 8 | Feature-Policy | 23 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/http/headers/feature-policy/picture-in-picture/index.md | 13 | Feature-Policy | 1 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/http/headers/feature-policy/picture-in-picture/index.md | 17 | Feature-Policy | 25 (keep), 71 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/http/headers/feature-policy/picture-in-picture/index.md | 33 | Feature-Policy | 17 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/media/autoplay_guide/index.md | 158 | Feature-Policy | 217 (keep), 287 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/media/autoplay_guide/index.md | 168 | Feature-Policy | 26 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/media/autoplay_guide/index.md | 171 | Feature-Policy | 1 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/media/autoplay_guide/index.md | 184 | Feature-Policy | 110 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/media/autoplay_guide/index.md | 187 | Feature-Policy | 1 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/media/autoplay_guide/index.md | 200 | Feature-Policy | 6 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/media/autoplay_guide/index.md | 203 | Feature-Policy | 1 (keep) |
| 670337ab37a9288655aaf15129aadb8a170d4de4 | files/zh-cn/web/media/autoplay_guide/index.md | 220 | Feature-Policy | 1 (keep) |
| 5055d9fbd1e519c0091d92300061d40d9686379e | files/ja/web/http/headers/permissions-policy/index.md | 2 | Feature-Policy | 8 (keep) |
| 5055d9fbd1e519c0091d92300061d40d9686379e | files/ja/web/http/headers/permissions-policy/index.md | 10 | Feature-Policy | 11 (keep) |
| 5055d9fbd1e519c0091d92300061d40d9686379e | files/ja/web/http/headers/permissions-policy/index.md | 30 | Feature-Policy | 1 (keep) |
| 5055d9fbd1e519c0091d92300061d40d9686379e | files/ja/web/http/headers/permissions-policy/index.md | 54 | Feature-Policy | 17 (keep) |
| 5055d9fbd1e519c0091d92300061d40d9686379e | files/ja/web/http/headers/permissions-policy/index.md | 56 | Feature-Policy | 17 (keep) |
| 5055d9fbd1e519c0091d92300061d40d9686379e | files/ja/web/http/headers/permissions-policy/index.md | 58 | Feature-Policy | 17 (keep) |
| 5055d9fbd1e519c0091d92300061d40d9686379e | files/ja/web/http/headers/permissions-policy/index.md | 60 | Feature-Policy | 17 (keep) |
| 5055d9fbd1e519c0091d92300061d40d9686379e | files/ja/web/http/headers/permissions-policy/index.md | 62 | Feature-Policy | 17 (keep) |
| 5055d9fbd1e519c0091d92300061d40d9686379e | files/ja/web/http/headers/permissions-policy/index.md | 64 | Feature-Policy | 17 (keep) |
| 5055d9fbd1e519c0091d92300061d40d9686379e | files/ja/web/http/headers/permissions-policy/index.md | 66 | Feature-Policy | 17 (keep) |
| 5055d9fbd1e519c0091d92300061d40d9686379e | files/ja/web/http/headers/permissions-policy/index.md | 68 | Feature-Policy | 17 (keep) |
| 5055d9fbd1e519c0091d92300061d40d9686379e | files/ja/web/http/headers/permissions-policy/index.md | 70 | Feature-Policy | 17 (keep) |
| 5055d9fbd1e519c0091d92300061d40d9686379e | files/ja/web/http/headers/permissions-policy/index.md | 72 | Feature-Policy | 17 (keep) |
| 5055d9fbd1e519c0091d92300061d40d9686379e | files/ja/web/http/headers/permissions-policy/index.md | 75 | Feature-Policy | 17 (keep) |
| 5055d9fbd1e519c0091d92300061d40d9686379e | files/ja/web/http/headers/permissions-policy/index.md | 77 | Feature-Policy | 17 (keep) |
| 5055d9fbd1e519c0091d92300061d40d9686379e | files/ja/web/http/headers/permissions-policy/index.md | 80 | Feature-Policy | 17 (keep) |
| 5055d9fbd1e519c0091d92300061d40d9686379e | files/ja/web/http/headers/permissions-policy/index.md | 82 | Feature-Policy | 17 (keep) |
| 5055d9fbd1e519c0091d92300061d40d9686379e | files/ja/web/http/headers/permissions-policy/index.md | 84 | Feature-Policy | 17 (keep) |
| 5055d9fbd1e519c0091d92300061d40d9686379e | files/ja/web/http/headers/permissions-policy/index.md | 87 | Feature-Policy | 17 (keep) |
| 5055d9fbd1e519c0091d92300061d40d9686379e | files/ja/web/http/headers/permissions-policy/index.md | 90 | Feature-Policy | 17 (keep) |
| 5055d9fbd1e519c0091d92300061d40d9686379e | files/ja/web/http/headers/permissions-policy/index.md | 92 | Feature-Policy | 17 (keep) |
| 5055d9fbd1e519c0091d92300061d40d9686379e | files/ja/web/http/headers/permissions-policy/index.md | 94 | Feature-Policy | 17 (keep) |
| 5055d9fbd1e519c0091d92300061d40d9686379e | files/ja/web/http/headers/permissions-policy/index.md | 96 | Feature-Policy | 17 (keep) |
| 5055d9fbd1e519c0091d92300061d40d9686379e | files/ja/web/http/headers/permissions-policy/index.md | 98 | Feature-Policy | 17 (keep) |
| 5055d9fbd1e519c0091d92300061d40d9686379e | files/ja/web/http/headers/permissions-policy/index.md | 100 | Feature-Policy | 17 (keep) |
| 5055d9fbd1e519c0091d92300061d40d9686379e | files/ja/web/http/headers/permissions-policy/index.md | 102 | Feature-Policy | 17 (keep) |
| 5055d9fbd1e519c0091d92300061d40d9686379e | files/ja/web/http/headers/permissions-policy/index.md | 104 | Feature-Policy | 17 (keep) |
| 5055d9fbd1e519c0091d92300061d40d9686379e | files/ja/web/http/headers/permissions-policy/index.md | 106 | Feature-Policy | 17 (keep) |
| 5055d9fbd1e519c0091d92300061d40d9686379e | files/ja/web/http/headers/permissions-policy/index.md | 108 | Feature-Policy | 17 (keep) |
| 5055d9fbd1e519c0091d92300061d40d9686379e | files/ja/web/http/headers/permissions-policy/index.md | 110 | Feature-Policy | 17 (keep) |
| 5055d9fbd1e519c0091d92300061d40d9686379e | files/ja/web/http/headers/permissions-policy/index.md | 112 | Feature-Policy | 17 (keep) |
| 5055d9fbd1e519c0091d92300061d40d9686379e | files/ja/web/http/headers/permissions-policy/index.md | 114 | Feature-Policy | 17 (keep) |
| 5055d9fbd1e519c0091d92300061d40d9686379e | files/ja/web/http/headers/permissions-policy/index.md | 116 | Feature-Policy | 17 (keep) |
| 5055d9fbd1e519c0091d92300061d40d9686379e | files/ja/web/http/headers/permissions-policy/index.md | 118 | Feature-Policy | 17 (keep) |
| 5055d9fbd1e519c0091d92300061d40d9686379e | files/ja/web/http/headers/permissions-policy/index.md | 120 | Feature-Policy | 17 (keep) |
| 5055d9fbd1e519c0091d92300061d40d9686379e | files/ja/web/http/headers/permissions-policy/index.md | 128 | Feature-Policy | 1 (keep) |
| 5055d9fbd1e519c0091d92300061d40d9686379e | files/ja/web/http/permissions_policy/index.md | 40 | Feature-Policy | 17 (keep) |
| 5055d9fbd1e519c0091d92300061d40d9686379e | files/ja/web/http/permissions_policy/index.md | 86 | Feature-Policy | 51 (keep) |
| 5055d9fbd1e519c0091d92300061d40d9686379e | files/ja/web/http/permissions_policy/index.md | 115 | Feature-Policy | 24 (keep) |
| 5055d9fbd1e519c0091d92300061d40d9686379e | files/ja/web/http/permissions_policy/index.md | 120 | Feature-Policy | 24 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/mozilla/firefox/releases/123/index.md | 41 | Feature-Policy | 86 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/api/navigator/getbattery/index.md | 13 | Feature-Policy | 40 (keep), 75 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/api/navigator/getbattery/index.md | 43 | Feature-Policy | 26 (keep), 59 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/api/navigator/getbattery/index.md | 74 | Feature-Policy | 4 (keep), 36 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/api/screen_wake_lock_api/index.md | 113 | Feature-Policy | 90 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/api/screen_wake_lock_api/index.md | 129 | Feature-Policy | 72 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/accelerometer/index.md | 2 | Feature-Policy | 9 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/accelerometer/index.md | 9 | Feature-Policy | 22 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/accelerometer/index.md | 14 | Feature-Policy | 1 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/accelerometer/index.md | 18 | Feature-Policy | 30 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/accelerometer/index.md | 34 | Feature-Policy | 17 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/ambient-light-sensor/index.md | 2 | Feature-Policy | 9 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/ambient-light-sensor/index.md | 9 | Feature-Policy | 22 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/ambient-light-sensor/index.md | 14 | Feature-Policy | 1 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/ambient-light-sensor/index.md | 18 | Feature-Policy | 30 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/ambient-light-sensor/index.md | 34 | Feature-Policy | 17 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/camera/index.md | 2 | Feature-Policy | 9 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/camera/index.md | 9 | Feature-Policy | 22 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/camera/index.md | 14 | Feature-Policy | 1 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/camera/index.md | 18 | Feature-Policy | 30 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/camera/index.md | 34 | Feature-Policy | 17 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/display-capture/index.md | 2 | Feature-Policy | 9 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/display-capture/index.md | 9 | Feature-Policy | 22 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/display-capture/index.md | 16 | Feature-Policy | 1 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/display-capture/index.md | 20 | Feature-Policy | 30 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/display-capture/index.md | 36 | Feature-Policy | 17 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/document-domain/index.md | 2 | Feature-Policy | 9 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/document-domain/index.md | 9 | Feature-Policy | 22 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/document-domain/index.md | 14 | Feature-Policy | 1 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/document-domain/index.md | 18 | Feature-Policy | 30 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/document-domain/index.md | 34 | Feature-Policy | 17 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/encrypted-media/index.md | 2 | Feature-Policy | 9 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/encrypted-media/index.md | 9 | Feature-Policy | 22 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/encrypted-media/index.md | 14 | Feature-Policy | 1 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/encrypted-media/index.md | 18 | Feature-Policy | 30 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/encrypted-media/index.md | 34 | Feature-Policy | 17 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/fullscreen/index.md | 2 | Feature-Policy | 9 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/fullscreen/index.md | 9 | Feature-Policy | 22 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/fullscreen/index.md | 19 | Feature-Policy | 1 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/fullscreen/index.md | 23 | Feature-Policy | 30 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/fullscreen/index.md | 36 | Feature-Policy | 1 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/fullscreen/index.md | 44 | Feature-Policy | 1 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/fullscreen/index.md | 65 | Feature-Policy | 17 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/geolocation/index.md | 2 | Feature-Policy | 9 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/geolocation/index.md | 9 | Feature-Policy | 22 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/geolocation/index.md | 16 | Feature-Policy | 1 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/geolocation/index.md | 20 | Feature-Policy | 30 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/geolocation/index.md | 33 | Feature-Policy | 1 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/geolocation/index.md | 41 | Feature-Policy | 1 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/geolocation/index.md | 62 | Feature-Policy | 17 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/microphone/index.md | 2 | Feature-Policy | 9 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/microphone/index.md | 9 | Feature-Policy | 22 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/microphone/index.md | 14 | Feature-Policy | 1 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/microphone/index.md | 18 | Feature-Policy | 30 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/microphone/index.md | 34 | Feature-Policy | 17 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/midi/index.md | 2 | Feature-Policy | 9 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/midi/index.md | 9 | Feature-Policy | 22 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/midi/index.md | 14 | Feature-Policy | 1 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/midi/index.md | 18 | Feature-Policy | 30 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/midi/index.md | 34 | Feature-Policy | 17 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/payment/index.md | 2 | Feature-Policy | 9 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/payment/index.md | 9 | Feature-Policy | 22 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/payment/index.md | 14 | Feature-Policy | 1 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/payment/index.md | 18 | Feature-Policy | 30 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/payment/index.md | 34 | Feature-Policy | 17 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/screen-wake-lock/index.md | 2 | Feature-Policy | 9 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/screen-wake-lock/index.md | 9 | Feature-Policy | 22 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/screen-wake-lock/index.md | 17 | Feature-Policy | 1 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/screen-wake-lock/index.md | 21 | Feature-Policy | 30 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/screen-wake-lock/index.md | 38 | Feature-Policy | 17 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/web-share/index.md | 2 | Feature-Policy | 9 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/web-share/index.md | 9 | Feature-Policy | 22 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/web-share/index.md | 14 | Feature-Policy | 1 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/web-share/index.md | 18 | Feature-Policy | 30 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/web-share/index.md | 36 | Feature-Policy | 17 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/xr-spatial-tracking/index.md | 2 | Feature-Policy | 9 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/xr-spatial-tracking/index.md | 9 | Feature-Policy | 22 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/xr-spatial-tracking/index.md | 14 | Feature-Policy | 1 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/xr-spatial-tracking/index.md | 18 | Feature-Policy | 30 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/http/reference/headers/permissions-policy/xr-spatial-tracking/index.md | 36 | Feature-Policy | 17 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/media/guides/autoplay/index.md | 185 | Feature-Policy | 108 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/media/guides/autoplay/index.md | 196 | Feature-Policy | 15 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/media/guides/autoplay/index.md | 199 | Feature-Policy | 1 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/media/guides/autoplay/index.md | 210 | Feature-Policy | 115 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/media/guides/autoplay/index.md | 213 | Feature-Policy | 1 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/media/guides/autoplay/index.md | 224 | Feature-Policy | 74 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/media/guides/autoplay/index.md | 227 | Feature-Policy | 1 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/media/guides/autoplay/index.md | 246 | Feature-Policy | 1 (keep) |
| f762886640bb06a0485b22c2005d8ae30de5c804 | files/ja/web/security/same-origin_policy/index.md | 60 | Feature-Policy | 122 (keep) |
