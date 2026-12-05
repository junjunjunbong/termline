# MDN answer key

English rows describe contributor edits. Japanese and Simplified Chinese rows describe edits to pages in those locale trees. A translated page can contain an English label.

| Language | Published lines | Literal lines | Other lines | Eligible retained tokens | Excluded tokens | Distinct paths | Revision and path pairs |
|---|---:|---:|---:|---:|---:|---:|---:|
| en | 108 | 278 | 0 | 81 | 91 | 81 | 81 |
| ja | 5 | 146 | 0 | — | — | 38 | 38 |
| zh-cn | 2 | 54 | 0 | — | — | 15 | 15 |

Test 1 has 7 published translation lines. Test 2 has 108 published English lines and 81 eligible positions. Repeated positions on one line count separately for retention. All selected parent documents exist.

## Landed edits

| Language | Commit | Published | Literal |
|---|---|---:|---:|
| en | [af967bb05269](https://github.com/mdn/content/commit/af967bb052695baa631c004b9b149c6f91920776) | 108 | 278 |
| ja | [03bd1c94651b](https://github.com/mdn/translated-content/commit/03bd1c94651bb163afe2f773e38c1cb3fdae661b) | 0 | 17 |
| zh-cn | [51cf7fa346b0](https://github.com/mdn/translated-content/commit/51cf7fa346b0052dd759ad8360078df9cd8a9969) | 2 | 54 |
| ja | [b241e0192edc](https://github.com/mdn/translated-content/commit/b241e0192edcc92b0a6ab595bcb507ce1439d49f) | 5 | 40 |
| zh-cn | [bd0dab5099cb](https://github.com/mdn/translated-content/commit/bd0dab5099cb79e8b859108d4be308074938f8cc) | 0 | 0 |
| ja | [59426724da3b](https://github.com/mdn/translated-content/commit/59426724da3bd7c0b62a2013f9724d053149c5f6) | 0 | 89 |

The Chinese accelerometer page was added without a parent page. Its landed edit supplies no historical fix coordinate. The Japanese migration sync changed machine-readable paths. The Japanese adoption also changed an English page title in the Japanese tree.

## Vocabulary and observed forms

All three languages receive the registered from-term from the old W3C title. The pre-migration glossaries mention the legacy header in the forbidden-header lists at English line 27, Japanese line 23 and Chinese line 22. None defines either name as a headword. The Chinese translation guide has no entry. The Japanese docs guide directory did not exist at the vocabulary revision. The adopted English title is recorded in the decision. All three languages lack a glossary-sourced successor.

Japanese contributors replaced 機能ポリシー with 権限ポリシー. The Chinese edits show 功能策略 and an English phrase in Chinese prose replaced with 权限策略. A bilingual parenthesis uses the singular English gloss permission policy in the child. These forms are evidence for the key only. 許可ポリシー occurs in new Japanese writing and supplies no separate term entry.

## Counts by document

Each link opens the complete parent page. The dates for selecting the English sources are Git committer times. The revision list records the exact English snapshots.

| Language | Parent page | Published | Literal | Other | Eligible | Excluded |
|---|---|---:|---:|---:|---:|---:|
| en | [files/en-us/glossary/forbidden_header_name/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/glossary/forbidden_header_name/index.md) | 0 | 1 | 0 | 0 | 0 |
| en | [files/en-us/mozilla/firefox/experimental_features/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/mozilla/firefox/experimental_features/index.md) | 1 | 0 | 0 | 2 | 1 |
| en | [files/en-us/web/api/absoluteorientationsensor/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/api/absoluteorientationsensor/index.md) | 1 | 0 | 0 | 0 | 1 |
| en | [files/en-us/web/api/accelerometer/accelerometer/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/api/accelerometer/accelerometer/index.md) | 1 | 0 | 0 | 0 | 1 |
| en | [files/en-us/web/api/accelerometer/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/api/accelerometer/index.md) | 1 | 0 | 0 | 0 | 1 |
| en | [files/en-us/web/api/ambientlightsensor/ambientlightsensor/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/api/ambientlightsensor/ambientlightsensor/index.md) | 1 | 0 | 0 | 0 | 1 |
| en | [files/en-us/web/api/ambientlightsensor/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/api/ambientlightsensor/index.md) | 1 | 0 | 0 | 0 | 1 |
| en | [files/en-us/web/api/credentialscontainer/get/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/api/credentialscontainer/get/index.md) | 0 | 2 | 0 | 0 | 0 |
| en | [files/en-us/web/api/document/domain/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/api/document/domain/index.md) | 0 | 2 | 0 | 0 | 0 |
| en | [files/en-us/web/api/document/featurepolicy/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/api/document/featurepolicy/index.md) | 1 | 1 | 0 | 8 | 0 |
| en | [files/en-us/web/api/document/pictureinpictureenabled/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/api/document/pictureinpictureenabled/index.md) | 0 | 1 | 0 | 0 | 0 |
| en | [files/en-us/web/api/element/requestfullscreen/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/api/element/requestfullscreen/index.md) | 2 | 0 | 0 | 0 | 0 |
| en | [files/en-us/web/api/featurepolicy/allowedfeatures/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/api/featurepolicy/allowedfeatures/index.md) | 4 | 2 | 0 | 12 | 0 |
| en | [files/en-us/web/api/featurepolicy/allowsfeature/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/api/featurepolicy/allowsfeature/index.md) | 2 | 0 | 0 | 11 | 0 |
| en | [files/en-us/web/api/featurepolicy/features/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/api/featurepolicy/features/index.md) | 2 | 1 | 0 | 9 | 1 |
| en | [files/en-us/web/api/featurepolicy/getallowlistforfeature/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/api/featurepolicy/getallowlistforfeature/index.md) | 3 | 1 | 0 | 10 | 1 |
| en | [files/en-us/web/api/featurepolicy/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/api/featurepolicy/index.md) | 3 | 2 | 0 | 11 | 1 |
| en | [files/en-us/web/api/fullscreen_api/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/api/fullscreen_api/index.md) | 1 | 0 | 0 | 0 | 2 |
| en | [files/en-us/web/api/gravitysensor/gravitysensor/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/api/gravitysensor/gravitysensor/index.md) | 1 | 0 | 0 | 0 | 2 |
| en | [files/en-us/web/api/gyroscope/gyroscope/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/api/gyroscope/gyroscope/index.md) | 1 | 0 | 0 | 0 | 1 |
| en | [files/en-us/web/api/gyroscope/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/api/gyroscope/index.md) | 1 | 0 | 0 | 0 | 1 |
| en | [files/en-us/web/api/htmliframeelement/featurepolicy/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/api/htmliframeelement/featurepolicy/index.md) | 1 | 1 | 0 | 9 | 0 |
| en | [files/en-us/web/api/linearaccelerationsensor/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/api/linearaccelerationsensor/index.md) | 1 | 0 | 0 | 0 | 1 |
| en | [files/en-us/web/api/linearaccelerationsensor/linearaccelerationsensor/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/api/linearaccelerationsensor/linearaccelerationsensor/index.md) | 1 | 0 | 0 | 0 | 1 |
| en | [files/en-us/web/api/magnetometer/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/api/magnetometer/index.md) | 1 | 0 | 0 | 0 | 1 |
| en | [files/en-us/web/api/magnetometer/magnetometer/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/api/magnetometer/magnetometer/index.md) | 1 | 0 | 0 | 0 | 1 |
| en | [files/en-us/web/api/mediadevices/getusermedia/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/api/mediadevices/getusermedia/index.md) | 5 | 2 | 0 | 0 | 4 |
| en | [files/en-us/web/api/navigator/canshare/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/api/navigator/canshare/index.md) | 0 | 1 | 0 | 0 | 0 |
| en | [files/en-us/web/api/navigator/getbattery/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/api/navigator/getbattery/index.md) | 0 | 2 | 0 | 0 | 2 |
| en | [files/en-us/web/api/navigator/getgamepads/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/api/navigator/getgamepads/index.md) | 1 | 0 | 0 | 0 | 1 |
| en | [files/en-us/web/api/navigator/share/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/api/navigator/share/index.md) | 0 | 1 | 0 | 0 | 1 |
| en | [files/en-us/web/api/orientationsensor/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/api/orientationsensor/index.md) | 1 | 0 | 0 | 0 | 1 |
| en | [files/en-us/web/api/payment_request_api/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/api/payment_request_api/index.md) | 1 | 0 | 0 | 0 | 0 |
| en | [files/en-us/web/api/picture-in-picture_api/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/api/picture-in-picture_api/index.md) | 1 | 1 | 0 | 0 | 2 |
| en | [files/en-us/web/api/relativeorientationsensor/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/api/relativeorientationsensor/index.md) | 1 | 0 | 0 | 0 | 1 |
| en | [files/en-us/web/api/relativeorientationsensor/relativeorientationsensor/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/api/relativeorientationsensor/relativeorientationsensor/index.md) | 1 | 0 | 0 | 0 | 1 |
| en | [files/en-us/web/api/reporting_api/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/api/reporting_api/index.md) | 0 | 3 | 0 | 0 | 0 |
| en | [files/en-us/web/api/screen_capture_api/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/api/screen_capture_api/index.md) | 2 | 0 | 0 | 0 | 2 |
| en | [files/en-us/web/api/screen_capture_api/using_screen_capture/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/api/screen_capture_api/using_screen_capture/index.md) | 1 | 1 | 0 | 0 | 0 |
| en | [files/en-us/web/api/screen_wake_lock_api/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/api/screen_wake_lock_api/index.md) | 2 | 0 | 0 | 0 | 3 |
| en | [files/en-us/web/api/sensor/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/api/sensor/index.md) | 1 | 0 | 0 | 0 | 1 |
| en | [files/en-us/web/api/sensor_apis/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/api/sensor_apis/index.md) | 2 | 1 | 0 | 2 | 1 |
| en | [files/en-us/web/api/serial/getports/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/api/serial/getports/index.md) | 1 | 0 | 0 | 0 | 0 |
| en | [files/en-us/web/api/serial/requestport/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/api/serial/requestport/index.md) | 1 | 0 | 0 | 0 | 0 |
| en | [files/en-us/web/api/web_share_api/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/api/web_share_api/index.md) | 0 | 1 | 0 | 0 | 0 |
| en | [files/en-us/web/api/webxr_device_api/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/api/webxr_device_api/index.md) | 0 | 1 | 0 | 0 | 0 |
| en | [files/en-us/web/api/webxr_device_api/permissions_and_security/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/api/webxr_device_api/permissions_and_security/index.md) | 2 | 0 | 0 | 0 | 0 |
| en | [files/en-us/web/api/window/gamepadconnected_event/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/api/window/gamepadconnected_event/index.md) | 1 | 0 | 0 | 0 | 0 |
| en | [files/en-us/web/api/window/gamepaddisconnected_event/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/api/window/gamepaddisconnected_event/index.md) | 1 | 0 | 0 | 0 | 0 |
| en | [files/en-us/web/api/xrsystem/issessionsupported/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/api/xrsystem/issessionsupported/index.md) | 1 | 0 | 0 | 0 | 0 |
| en | [files/en-us/web/api/xrsystem/requestsession/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/api/xrsystem/requestsession/index.md) | 1 | 1 | 0 | 0 | 0 |
| en | [files/en-us/web/html/element/iframe/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/html/element/iframe/index.md) | 1 | 0 | 0 | 0 | 1 |
| en | [files/en-us/web/http/feature_policy/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/http/feature_policy/index.md) | 7 | 7 | 0 | 3 | 13 |
| en | [files/en-us/web/http/headers/feature-policy/accelerometer/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/http/headers/feature-policy/accelerometer/index.md) | 1 | 8 | 0 | 0 | 1 |
| en | [files/en-us/web/http/headers/feature-policy/ambient-light-sensor/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/http/headers/feature-policy/ambient-light-sensor/index.md) | 1 | 8 | 0 | 0 | 1 |
| en | [files/en-us/web/http/headers/feature-policy/autoplay/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/http/headers/feature-policy/autoplay/index.md) | 1 | 9 | 0 | 0 | 1 |
| en | [files/en-us/web/http/headers/feature-policy/battery/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/http/headers/feature-policy/battery/index.md) | 1 | 8 | 0 | 0 | 1 |
| en | [files/en-us/web/http/headers/feature-policy/camera/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/http/headers/feature-policy/camera/index.md) | 1 | 9 | 0 | 0 | 1 |
| en | [files/en-us/web/http/headers/feature-policy/display-capture/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/http/headers/feature-policy/display-capture/index.md) | 1 | 8 | 0 | 0 | 1 |
| en | [files/en-us/web/http/headers/feature-policy/document-domain/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/http/headers/feature-policy/document-domain/index.md) | 1 | 9 | 0 | 0 | 1 |
| en | [files/en-us/web/http/headers/feature-policy/encrypted-media/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/http/headers/feature-policy/encrypted-media/index.md) | 1 | 9 | 0 | 0 | 1 |
| en | [files/en-us/web/http/headers/feature-policy/fullscreen/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/http/headers/feature-policy/fullscreen/index.md) | 3 | 11 | 0 | 0 | 1 |
| en | [files/en-us/web/http/headers/feature-policy/gamepad/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/http/headers/feature-policy/gamepad/index.md) | 3 | 10 | 0 | 0 | 1 |
| en | [files/en-us/web/http/headers/feature-policy/geolocation/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/http/headers/feature-policy/geolocation/index.md) | 3 | 10 | 0 | 0 | 1 |
| en | [files/en-us/web/http/headers/feature-policy/gyroscope/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/http/headers/feature-policy/gyroscope/index.md) | 1 | 8 | 0 | 0 | 1 |
| en | [files/en-us/web/http/headers/feature-policy/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/http/headers/feature-policy/index.md) | 3 | 32 | 0 | 2 | 11 |
| en | [files/en-us/web/http/headers/feature-policy/magnetometer/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/http/headers/feature-policy/magnetometer/index.md) | 1 | 8 | 0 | 0 | 1 |
| en | [files/en-us/web/http/headers/feature-policy/microphone/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/http/headers/feature-policy/microphone/index.md) | 1 | 9 | 0 | 0 | 1 |
| en | [files/en-us/web/http/headers/feature-policy/midi/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/http/headers/feature-policy/midi/index.md) | 1 | 9 | 0 | 0 | 1 |
| en | [files/en-us/web/http/headers/feature-policy/payment/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/http/headers/feature-policy/payment/index.md) | 1 | 9 | 0 | 0 | 1 |
| en | [files/en-us/web/http/headers/feature-policy/picture-in-picture/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/http/headers/feature-policy/picture-in-picture/index.md) | 1 | 8 | 0 | 0 | 2 |
| en | [files/en-us/web/http/headers/feature-policy/publickey-credentials-get/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/http/headers/feature-policy/publickey-credentials-get/index.md) | 1 | 8 | 0 | 0 | 1 |
| en | [files/en-us/web/http/headers/feature-policy/screen-wake-lock/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/http/headers/feature-policy/screen-wake-lock/index.md) | 1 | 9 | 0 | 0 | 1 |
| en | [files/en-us/web/http/headers/feature-policy/speaker-selection/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/http/headers/feature-policy/speaker-selection/index.md) | 1 | 9 | 0 | 0 | 1 |
| en | [files/en-us/web/http/headers/feature-policy/usb/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/http/headers/feature-policy/usb/index.md) | 1 | 8 | 0 | 0 | 1 |
| en | [files/en-us/web/http/headers/feature-policy/web-share/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/http/headers/feature-policy/web-share/index.md) | 1 | 8 | 0 | 0 | 1 |
| en | [files/en-us/web/http/headers/feature-policy/xr-spatial-tracking/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/http/headers/feature-policy/xr-spatial-tracking/index.md) | 1 | 9 | 0 | 0 | 1 |
| en | [files/en-us/web/http/headers/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/http/headers/index.md) | 0 | 1 | 0 | 0 | 0 |
| en | [files/en-us/web/media/autoplay_guide/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/media/autoplay_guide/index.md) | 6 | 7 | 0 | 0 | 0 |
| en | [files/en-us/web/privacy/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/privacy/index.md) | 3 | 0 | 0 | 2 | 3 |
| en | [files/en-us/web/security/same-origin_policy/index.md at 73425a9a](https://github.com/mdn/content/blob/73425a9a49afe00f5f55aeb8135089a47356d496/files/en-us/web/security/same-origin_policy/index.md) | 0 | 1 | 0 | 0 | 0 |
| ja | [files/ja/web/http/headers/feature-policy/accelerometer/index.md at 2f3d0058](https://github.com/mdn/translated-content/blob/2f3d00586129f591fea80a3cc7cfaeac5fc0fd81/files/ja/web/http/headers/feature-policy/accelerometer/index.md) | 0 | 1 | 0 | 0 | 0 |
| ja | [files/ja/web/http/headers/feature-policy/ambient-light-sensor/index.md at 2f3d0058](https://github.com/mdn/translated-content/blob/2f3d00586129f591fea80a3cc7cfaeac5fc0fd81/files/ja/web/http/headers/feature-policy/ambient-light-sensor/index.md) | 0 | 1 | 0 | 0 | 0 |
| ja | [files/ja/web/http/headers/feature-policy/autoplay/index.md at 2f3d0058](https://github.com/mdn/translated-content/blob/2f3d00586129f591fea80a3cc7cfaeac5fc0fd81/files/ja/web/http/headers/feature-policy/autoplay/index.md) | 0 | 1 | 0 | 0 | 0 |
| ja | [files/ja/web/http/headers/feature-policy/battery/index.md at 2f3d0058](https://github.com/mdn/translated-content/blob/2f3d00586129f591fea80a3cc7cfaeac5fc0fd81/files/ja/web/http/headers/feature-policy/battery/index.md) | 0 | 1 | 0 | 0 | 0 |
| ja | [files/ja/web/http/headers/feature-policy/camera/index.md at 2f3d0058](https://github.com/mdn/translated-content/blob/2f3d00586129f591fea80a3cc7cfaeac5fc0fd81/files/ja/web/http/headers/feature-policy/camera/index.md) | 0 | 1 | 0 | 0 | 0 |
| ja | [files/ja/web/http/headers/feature-policy/display-capture/index.md at 2f3d0058](https://github.com/mdn/translated-content/blob/2f3d00586129f591fea80a3cc7cfaeac5fc0fd81/files/ja/web/http/headers/feature-policy/display-capture/index.md) | 0 | 1 | 0 | 0 | 0 |
| ja | [files/ja/web/http/headers/feature-policy/document-domain/index.md at 2f3d0058](https://github.com/mdn/translated-content/blob/2f3d00586129f591fea80a3cc7cfaeac5fc0fd81/files/ja/web/http/headers/feature-policy/document-domain/index.md) | 0 | 1 | 0 | 0 | 0 |
| ja | [files/ja/web/http/headers/feature-policy/encrypted-media/index.md at 2f3d0058](https://github.com/mdn/translated-content/blob/2f3d00586129f591fea80a3cc7cfaeac5fc0fd81/files/ja/web/http/headers/feature-policy/encrypted-media/index.md) | 0 | 1 | 0 | 0 | 0 |
| ja | [files/ja/web/http/headers/feature-policy/fullscreen/index.md at 2f3d0058](https://github.com/mdn/translated-content/blob/2f3d00586129f591fea80a3cc7cfaeac5fc0fd81/files/ja/web/http/headers/feature-policy/fullscreen/index.md) | 0 | 1 | 0 | 0 | 0 |
| ja | [files/ja/web/http/headers/feature-policy/geolocation/index.md at 2f3d0058](https://github.com/mdn/translated-content/blob/2f3d00586129f591fea80a3cc7cfaeac5fc0fd81/files/ja/web/http/headers/feature-policy/geolocation/index.md) | 0 | 1 | 0 | 0 | 0 |
| ja | [files/ja/web/http/headers/feature-policy/index.md at 2f3d0058](https://github.com/mdn/translated-content/blob/2f3d00586129f591fea80a3cc7cfaeac5fc0fd81/files/ja/web/http/headers/feature-policy/index.md) | 0 | 1 | 0 | 0 | 0 |
| ja | [files/ja/web/http/headers/feature-policy/microphone/index.md at 2f3d0058](https://github.com/mdn/translated-content/blob/2f3d00586129f591fea80a3cc7cfaeac5fc0fd81/files/ja/web/http/headers/feature-policy/microphone/index.md) | 0 | 1 | 0 | 0 | 0 |
| ja | [files/ja/web/http/headers/feature-policy/midi/index.md at 2f3d0058](https://github.com/mdn/translated-content/blob/2f3d00586129f591fea80a3cc7cfaeac5fc0fd81/files/ja/web/http/headers/feature-policy/midi/index.md) | 0 | 1 | 0 | 0 | 0 |
| ja | [files/ja/web/http/headers/feature-policy/payment/index.md at 2f3d0058](https://github.com/mdn/translated-content/blob/2f3d00586129f591fea80a3cc7cfaeac5fc0fd81/files/ja/web/http/headers/feature-policy/payment/index.md) | 0 | 1 | 0 | 0 | 0 |
| ja | [files/ja/web/http/headers/feature-policy/screen-wake-lock/index.md at 2f3d0058](https://github.com/mdn/translated-content/blob/2f3d00586129f591fea80a3cc7cfaeac5fc0fd81/files/ja/web/http/headers/feature-policy/screen-wake-lock/index.md) | 0 | 1 | 0 | 0 | 0 |
| ja | [files/ja/web/http/headers/feature-policy/web-share/index.md at 2f3d0058](https://github.com/mdn/translated-content/blob/2f3d00586129f591fea80a3cc7cfaeac5fc0fd81/files/ja/web/http/headers/feature-policy/web-share/index.md) | 0 | 1 | 0 | 0 | 0 |
| ja | [files/ja/web/http/headers/feature-policy/xr-spatial-tracking/index.md at 2f3d0058](https://github.com/mdn/translated-content/blob/2f3d00586129f591fea80a3cc7cfaeac5fc0fd81/files/ja/web/http/headers/feature-policy/xr-spatial-tracking/index.md) | 0 | 1 | 0 | 0 | 0 |
| ja | [files/ja/web/http/headers/permissions-policy/index.md at 5055d9fb](https://github.com/mdn/translated-content/blob/5055d9fbd1e519c0091d92300061d40d9686379e/files/ja/web/http/headers/permissions-policy/index.md) | 4 | 36 | 0 | 0 | 0 |
| ja | [files/ja/web/http/permissions_policy/index.md at 5055d9fb](https://github.com/mdn/translated-content/blob/5055d9fbd1e519c0091d92300061d40d9686379e/files/ja/web/http/permissions_policy/index.md) | 1 | 4 | 0 | 0 | 0 |
| ja | [files/ja/mozilla/firefox/releases/123/index.md at f7628866](https://github.com/mdn/translated-content/blob/f762886640bb06a0485b22c2005d8ae30de5c804/files/ja/mozilla/firefox/releases/123/index.md) | 0 | 1 | 0 | 0 | 0 |
| ja | [files/ja/web/api/navigator/getbattery/index.md at f7628866](https://github.com/mdn/translated-content/blob/f762886640bb06a0485b22c2005d8ae30de5c804/files/ja/web/api/navigator/getbattery/index.md) | 0 | 3 | 0 | 0 | 0 |
| ja | [files/ja/web/api/screen_wake_lock_api/index.md at f7628866](https://github.com/mdn/translated-content/blob/f762886640bb06a0485b22c2005d8ae30de5c804/files/ja/web/api/screen_wake_lock_api/index.md) | 0 | 2 | 0 | 0 | 0 |
| ja | [files/ja/web/http/reference/headers/permissions-policy/accelerometer/index.md at f7628866](https://github.com/mdn/translated-content/blob/f762886640bb06a0485b22c2005d8ae30de5c804/files/ja/web/http/reference/headers/permissions-policy/accelerometer/index.md) | 0 | 5 | 0 | 0 | 0 |
| ja | [files/ja/web/http/reference/headers/permissions-policy/ambient-light-sensor/index.md at f7628866](https://github.com/mdn/translated-content/blob/f762886640bb06a0485b22c2005d8ae30de5c804/files/ja/web/http/reference/headers/permissions-policy/ambient-light-sensor/index.md) | 0 | 5 | 0 | 0 | 0 |
| ja | [files/ja/web/http/reference/headers/permissions-policy/camera/index.md at f7628866](https://github.com/mdn/translated-content/blob/f762886640bb06a0485b22c2005d8ae30de5c804/files/ja/web/http/reference/headers/permissions-policy/camera/index.md) | 0 | 5 | 0 | 0 | 0 |
| ja | [files/ja/web/http/reference/headers/permissions-policy/display-capture/index.md at f7628866](https://github.com/mdn/translated-content/blob/f762886640bb06a0485b22c2005d8ae30de5c804/files/ja/web/http/reference/headers/permissions-policy/display-capture/index.md) | 0 | 5 | 0 | 0 | 0 |
| ja | [files/ja/web/http/reference/headers/permissions-policy/document-domain/index.md at f7628866](https://github.com/mdn/translated-content/blob/f762886640bb06a0485b22c2005d8ae30de5c804/files/ja/web/http/reference/headers/permissions-policy/document-domain/index.md) | 0 | 5 | 0 | 0 | 0 |
| ja | [files/ja/web/http/reference/headers/permissions-policy/encrypted-media/index.md at f7628866](https://github.com/mdn/translated-content/blob/f762886640bb06a0485b22c2005d8ae30de5c804/files/ja/web/http/reference/headers/permissions-policy/encrypted-media/index.md) | 0 | 5 | 0 | 0 | 0 |
| ja | [files/ja/web/http/reference/headers/permissions-policy/fullscreen/index.md at f7628866](https://github.com/mdn/translated-content/blob/f762886640bb06a0485b22c2005d8ae30de5c804/files/ja/web/http/reference/headers/permissions-policy/fullscreen/index.md) | 0 | 7 | 0 | 0 | 0 |
| ja | [files/ja/web/http/reference/headers/permissions-policy/geolocation/index.md at f7628866](https://github.com/mdn/translated-content/blob/f762886640bb06a0485b22c2005d8ae30de5c804/files/ja/web/http/reference/headers/permissions-policy/geolocation/index.md) | 0 | 7 | 0 | 0 | 0 |
| ja | [files/ja/web/http/reference/headers/permissions-policy/microphone/index.md at f7628866](https://github.com/mdn/translated-content/blob/f762886640bb06a0485b22c2005d8ae30de5c804/files/ja/web/http/reference/headers/permissions-policy/microphone/index.md) | 0 | 5 | 0 | 0 | 0 |
| ja | [files/ja/web/http/reference/headers/permissions-policy/midi/index.md at f7628866](https://github.com/mdn/translated-content/blob/f762886640bb06a0485b22c2005d8ae30de5c804/files/ja/web/http/reference/headers/permissions-policy/midi/index.md) | 0 | 5 | 0 | 0 | 0 |
| ja | [files/ja/web/http/reference/headers/permissions-policy/payment/index.md at f7628866](https://github.com/mdn/translated-content/blob/f762886640bb06a0485b22c2005d8ae30de5c804/files/ja/web/http/reference/headers/permissions-policy/payment/index.md) | 0 | 5 | 0 | 0 | 0 |
| ja | [files/ja/web/http/reference/headers/permissions-policy/screen-wake-lock/index.md at f7628866](https://github.com/mdn/translated-content/blob/f762886640bb06a0485b22c2005d8ae30de5c804/files/ja/web/http/reference/headers/permissions-policy/screen-wake-lock/index.md) | 0 | 5 | 0 | 0 | 0 |
| ja | [files/ja/web/http/reference/headers/permissions-policy/web-share/index.md at f7628866](https://github.com/mdn/translated-content/blob/f762886640bb06a0485b22c2005d8ae30de5c804/files/ja/web/http/reference/headers/permissions-policy/web-share/index.md) | 0 | 5 | 0 | 0 | 0 |
| ja | [files/ja/web/http/reference/headers/permissions-policy/xr-spatial-tracking/index.md at f7628866](https://github.com/mdn/translated-content/blob/f762886640bb06a0485b22c2005d8ae30de5c804/files/ja/web/http/reference/headers/permissions-policy/xr-spatial-tracking/index.md) | 0 | 5 | 0 | 0 | 0 |
| ja | [files/ja/web/media/guides/autoplay/index.md at f7628866](https://github.com/mdn/translated-content/blob/f762886640bb06a0485b22c2005d8ae30de5c804/files/ja/web/media/guides/autoplay/index.md) | 0 | 8 | 0 | 0 | 0 |
| ja | [files/ja/web/security/same-origin_policy/index.md at f7628866](https://github.com/mdn/translated-content/blob/f762886640bb06a0485b22c2005d8ae30de5c804/files/ja/web/security/same-origin_policy/index.md) | 0 | 1 | 0 | 0 | 0 |
| zh-cn | [files/zh-cn/glossary/forbidden_header_name/index.md at 670337ab](https://github.com/mdn/translated-content/blob/670337ab37a9288655aaf15129aadb8a170d4de4/files/zh-cn/glossary/forbidden_header_name/index.md) | 0 | 1 | 0 | 0 | 0 |
| zh-cn | [files/zh-cn/web/api/accelerometer/index.md at 670337ab](https://github.com/mdn/translated-content/blob/670337ab37a9288655aaf15129aadb8a170d4de4/files/zh-cn/web/api/accelerometer/index.md) | 0 | 1 | 0 | 0 | 0 |
| zh-cn | [files/zh-cn/web/api/document/domain/index.md at 670337ab](https://github.com/mdn/translated-content/blob/670337ab37a9288655aaf15129aadb8a170d4de4/files/zh-cn/web/api/document/domain/index.md) | 0 | 1 | 0 | 0 | 0 |
| zh-cn | [files/zh-cn/web/api/document/pictureinpictureenabled/index.md at 670337ab](https://github.com/mdn/translated-content/blob/670337ab37a9288655aaf15129aadb8a170d4de4/files/zh-cn/web/api/document/pictureinpictureenabled/index.md) | 0 | 1 | 0 | 0 | 0 |
| zh-cn | [files/zh-cn/web/api/picture-in-picture_api/index.md at 670337ab](https://github.com/mdn/translated-content/blob/670337ab37a9288655aaf15129aadb8a170d4de4/files/zh-cn/web/api/picture-in-picture_api/index.md) | 0 | 1 | 0 | 0 | 0 |
| zh-cn | [files/zh-cn/web/api/screen_capture_api/index.md at 670337ab](https://github.com/mdn/translated-content/blob/670337ab37a9288655aaf15129aadb8a170d4de4/files/zh-cn/web/api/screen_capture_api/index.md) | 0 | 1 | 0 | 0 | 0 |
| zh-cn | [files/zh-cn/web/api/screen_capture_api/using_screen_capture/index.md at 670337ab](https://github.com/mdn/translated-content/blob/670337ab37a9288655aaf15129aadb8a170d4de4/files/zh-cn/web/api/screen_capture_api/using_screen_capture/index.md) | 0 | 2 | 0 | 0 | 0 |
| zh-cn | [files/zh-cn/web/api/sensor_apis/index.md at 670337ab](https://github.com/mdn/translated-content/blob/670337ab37a9288655aaf15129aadb8a170d4de4/files/zh-cn/web/api/sensor_apis/index.md) | 1 | 1 | 0 | 0 | 0 |
| zh-cn | [files/zh-cn/web/api/xmlhttprequest/index.md at 670337ab](https://github.com/mdn/translated-content/blob/670337ab37a9288655aaf15129aadb8a170d4de4/files/zh-cn/web/api/xmlhttprequest/index.md) | 0 | 1 | 0 | 0 | 0 |
| zh-cn | [files/zh-cn/web/http/feature_policy/index.md at 670337ab](https://github.com/mdn/translated-content/blob/670337ab37a9288655aaf15129aadb8a170d4de4/files/zh-cn/web/http/feature_policy/index.md) | 0 | 2 | 0 | 0 | 0 |
| zh-cn | [files/zh-cn/web/http/headers/feature-policy/autoplay/index.md at 670337ab](https://github.com/mdn/translated-content/blob/670337ab37a9288655aaf15129aadb8a170d4de4/files/zh-cn/web/http/headers/feature-policy/autoplay/index.md) | 0 | 6 | 0 | 0 | 0 |
| zh-cn | [files/zh-cn/web/http/headers/feature-policy/camera/index.md at 670337ab](https://github.com/mdn/translated-content/blob/670337ab37a9288655aaf15129aadb8a170d4de4/files/zh-cn/web/http/headers/feature-policy/camera/index.md) | 0 | 6 | 0 | 0 | 0 |
| zh-cn | [files/zh-cn/web/http/headers/feature-policy/index.md at 670337ab](https://github.com/mdn/translated-content/blob/670337ab37a9288655aaf15129aadb8a170d4de4/files/zh-cn/web/http/headers/feature-policy/index.md) | 1 | 16 | 0 | 0 | 0 |
| zh-cn | [files/zh-cn/web/http/headers/feature-policy/picture-in-picture/index.md at 670337ab](https://github.com/mdn/translated-content/blob/670337ab37a9288655aaf15129aadb8a170d4de4/files/zh-cn/web/http/headers/feature-policy/picture-in-picture/index.md) | 0 | 6 | 0 | 0 | 0 |
| zh-cn | [files/zh-cn/web/media/autoplay_guide/index.md at 670337ab](https://github.com/mdn/translated-content/blob/670337ab37a9288655aaf15129aadb8a170d4de4/files/zh-cn/web/media/autoplay_guide/index.md) | 0 | 8 | 0 | 0 | 0 |

## Reproduction

From the repository root, run the following with the MDN partial clones in place.

```sh
uv run --no-project python data/checks/mdn/build/build.py --check
```

The command regenerates the tables in memory, checks their bytes and prints matching SHA-256 digests. Omit the flag to write the tables, summary and manifest. The manifest also covers the source code, notice and protocol. Its own digest is printed separately.
