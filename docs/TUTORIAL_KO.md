# termline 한국어 클릭 튜토리얼

[English demo walkthrough](TUTORIAL.md) · 한국어

**뷰어에서 판단 원리를 보고, 리뷰 페이지에서 사람의 선택을 연습한 뒤, 내 프로젝트의 `/termline:start`로 연결한다.** 이 순서로 따라가면 화면과 명령을 구분하면서 직접 시연할 수 있다.

- 기준 코드: [`main`의 `0212042b69e4e79f6d9270f8193ef6e326f95498`][base]. 호스팅된 사이트는 이후 배포에 따라 달라질 수 있다.
- 예상 소요: 약 **35-50분**. 아래 시간은 실습을 위한 추정이며, Python·uv·Claude Code 설치 시간은 제외한다.
- 확인 범위: 2026-12-11 KST에 호스팅된 뷰어의 클릭 결과를 직접 확인했다. 리뷰 데모는 로컬 실행, HTTP 응답, 한국어 행의 유지 결정 저장, 종료를 확인했고, 화면 버튼의 동작은 `review.html`과 대조했다. 3부는 명령 정의와 화면 코드를 근거로 썼으며, 사용자의 Claude Code 프로젝트에서 실행한 기록은 아니다.

## 0부. 한눈에 보는 지도

**예상 소요: 2분.** 표의 세 행은 서로 다른 역할이다.

| 구분 | 여는 방법 | 주소 모양 | 보여 주는 데이터 | 할 수 있는 일 | 내 문서를 바꾸는가 |
|---|---|---|---|---|---|
| **뷰어** | [호스팅된 뷰어][viewer]를 열거나, 2부의 로컬 뷰어 서버를 실행한다. | `https://junjunjunbong.github.io/termline/` 또는 `http://127.0.0.1:8473/`. 화면에 따라 `#story`, `#plan` 등이 붙는다. | 배포된 **Quickstart**, **Kubernetes** 예제의 저장된 데이터. | 변경 미리보기, 판단 근거, 용어, 저장된 초안 검사 결과를 본다. 번역 연결을 제외한 결과를 브라우저 메모리에서 다시 계산한다. | **아니요.** 문서와 저장된 결정을 쓰지 않는다. |
| **리뷰 페이지** | Claude Code의 세 명령이 제공하는 URL을 열거나, `review_demo.py`가 출력한 주소를 연다. | `http://127.0.0.1:<임의 포트>/<임의 토큰>/`. 브라우저 탭 제목은 **termline · Review decisions**. | 명령을 실행한 프로젝트의 용어 후보·문서. 2부 데모에서는 임시 핸드북 사본. | 표준 이름을 고른다. 문장별 변경을 유지·수정·보류한다. 근거를 확인한다. | **문서 본문은 아직 바꾸지 않는다.** 표준 용어와 사람의 결정은 저장한다. |
| **Claude Code 명령** | Claude Code 채팅에 `/termline:start`, `/termline:review`, `/termline:rename`을 입력한다. | 웹 주소가 아닌 채팅 명령. 진행 중 로컬 리뷰 페이지 URL을 알려 준다. | 현재 프로젝트의 문서와 공유 용어 데이터. | 용어를 찾고, 리뷰를 준비하고, 최종 변경 전후를 보여 준다. | **마지막 채팅에서 현재 변경 내용을 보고 “예”라고 확인한 뒤 문서 본문을 바꾼다.** |

실습 순서는 **뷰어 → 임시 리뷰 데모 → 내 프로젝트의 Claude Code 명령**이다.<br>
실제 프로젝트에서는 **채팅에서 명령 → 브라우저에서 표준 선택 → 브라우저에서 문서 검토 → 채팅에서 최종 승인**으로 이어진다.<br>
뷰어는 시연용 보기 화면이며 실제 프로젝트 흐름의 필수 단계가 아니다.<br>
**`/termline:start`가 여는 화면은 리뷰 페이지다. GitHub Pages 뷰어가 아니다.**<br>
“문서를 바꾼다”는 본문 수정을 뜻한다. 초기 설정, 용어 데이터, 판단 기록은 그 전에 저장될 수 있다.

근거: [README의 세 명령과 시작 안내][src-readme], [뷰어의 시작 화면 선택][src-app], [리뷰 화면][src-review], [start 명령][src-start].

## 1부. 뷰어 따라가기 — 설치 없이 브라우저만 사용

**예상 소요: 12-15분 / 10단계.** 이 부에서는 터미널이나 Claude Code가 필요 없다.

### 1. 시작 화면을 확인한다

**plan**은 문서에서 용어가 나온 각 위치를 변경·유지·사람 검토 등으로 분류한 변경 계획이다.

- **어디서:** 웹 브라우저.
- **무엇을 클릭:** [호스팅된 뷰어][viewer]를 연다. 다른 데이터가 보이면 **Dataset**에서 **Quickstart**를 선택하고 **One rename**을 클릭한다.
- **화면에 보여야 하는 것:** 큰 제목 **One rename, end to end**. 위쪽에 **One rename**, **Change plan**, **Evidence**, **Vocabulary**, **Draft checks** 탭이 보인다.
- **뜻:** 주소에 `?data=`가 없으면 `quickstart.json.gz`를 읽는다. 화면을 지정한 hash도 없으면 `#story`에 해당하는 **One rename**을 보여 준다. 주소창에 `#story`가 실제로 붙어 있지 않아도 정상이다.
- **안 보이면 확인:** **Dataset**이 **Quickstart**인지 확인한다. **Kubernetes**에서는 **One rename** 탭이 없다. 로딩 문구만 계속 보이면 JavaScript와 데이터 파일 다운로드가 허용되는지 확인한다.

근거: [app.js][src-app], [index.html][src-index].

### 2. 한국어 이름이 바뀌는 미리보기를 읽는다

**translation link**는 번역 문장·문단과 대응하는 원문 문장·문단을 잇는 연결이다.

**verdict**는 용어가 등장한 한 위치를 바꿀지, 유지할지, 사람이 결정할지 내린 판정이다.

- **어디서:** **One rename**의 **A sentence from the Korean handbook** 카드.
- **무엇을 클릭:** 아직 카드를 누르지 말고 **Before**, **After the rename**, **English source**를 차례로 읽는다.
- **화면에 보여야 하는 것:** **Before**는 `시험 묶음을 준비하고 기준 답안을 첨부한다.`이고, **After the rename**은 `평가 묶음을 준비하고 기준 답안을 첨부한다.`이다. **English source**에는 `Prepare an evaluation batch and attach a reference answer.`가 보이며, 판정은 **Renamed automatically**다.
- **뜻:** 영어 원문은 이미 새 이름 `evaluation batch`를 쓴다. termline은 연결된 원문을 근거로 한국어도 등록된 새 이름 `평가 묶음`을 쓰도록 제안한다.
- **안 보이면 확인:** **Dataset → Quickstart → One rename**으로 돌아온다. 이전 실험으로 **Restore the link**가 보이면 먼저 눌러 연결을 복원한다. 첫 화면의 단순한 **Before** 표시부터 다시 보고 싶으면 페이지를 새로 고친다.

근거: [README의 One rename 안내][src-readme], [한국어 카드 코드][src-story], [Quickstart 한국어 원문][src-ko], [영어 원문][src-en].

### 3. 연결 하나를 제거해 판단이 달라지는지 본다

- **어디서:** 한국어 카드와 함께 있는 연결 실험 버튼.
- **무엇을 클릭:** **Remove this link and rerun**.
- **화면에 보여야 하는 것:** 처음에는 **Loading Relate in your browser…**가 잠시 보일 수 있다. 계산이 끝나면 버튼은 **Restore the link**로 바뀐다. **Before · saved**에는 `평가 묶음`과 **Renamed automatically**, **After · computed now**에는 `시험 묶음`과 **Needs a person**이 보인다.
- **뜻:** 한국어와 영어 사이의 연결 하나를 메모리에서 빼면, 이 한국어 문장을 자동으로 바꿀 원문 근거가 부족해진다. 실제 파일을 되돌린 것이 아니라, 근거를 뺀 경우의 판정을 비교한 것이다.
- **안 보이면 확인:** 계산이 끝났는지 확인한다. **Showing the saved result. The live run could not start:**로 시작하는 안내가 있으면 재계산이 실패한 상태다. 이때 보이는 저장 결과를 재계산 성공으로 설명하지 않는다. 브라우저의 WebAssembly 지원과 리소스 다운로드를 확인한다.

**여기서 혼동하기 쉬운 점:** 2단계의 **Before**는 원문이다. 지금의 **Before · saved**는 *저장된 판정을 적용한 미리보기*이므로 이미 `평가 묶음`이다.

근거: [재계산 상태][src-app], [단일 연결 제거][src-live], [비교 열][src-live-view].

### 4. 연결을 복원한다

- **어디서:** 한국어 카드 옆.
- **무엇을 클릭:** **Restore the link**.
- **화면에 보여야 하는 것:** **After · computed now**도 `평가 묶음`과 **Renamed automatically**로 돌아온다. 버튼 이름은 다시 **Remove this link and rerun**이 된다.
- **뜻:** 원문 근거가 돌아오면 같은 문장을 다시 자동 변경 대상으로 판단한다. 화면의 **Renamed automatically**는 이 미리보기의 판정이며, 내 문서가 저장되었다는 표시가 아니다.
- **안 보이면 확인:** **Withhold translation links**가 켜져 있으면 끄고 다시 비교한다. 이 스위치는 전체 번역 연결을 제외하는 기능이며, 방금 누른 버튼은 해당 문장의 연결 하나를 다룬다.

근거: [Story의 버튼 설명][src-story], [연결 비교 코드][src-live-view], [전체 연결 스위치][src-plan].

### 5. 바꾸지 않는 플래그와 사람이 볼 문장을 확인한다

**passage**는 용어의 앞뒤 맥락을 담는 문장이나 문단 구간이다.

- **어디서:** **One rename** 화면 아래의 **A protected literal**, **A passage for review** 카드.
- **무엇을 클릭:** 우선 두 카드의 문장과 판정을 읽는다. 근거를 더 보고 싶으면 해당 카드의 **Open evidence →**를 누르고, 돌아올 때 **One rename**을 누른다.
- **화면에 보여야 하는 것:** **A protected literal**에는 `The archived command uses --test-batch.`와 **Kept**가 보인다. **A passage for review**에는 `Inspect the pilot test batch with its owner.`와 **Needs a person**이 보인다.
- **뜻:** `--test-batch`는 프로그램이 받는 고정된 옵션 이름이므로 유지한다. pilot 문장은 담당자가 범위를 확인해야 하므로 자동 변경하지 않는다.
- **안 보이면 확인:** 아래로 스크롤하고 **Dataset**이 **Quickstart**인지 확인한다. 뷰어에서 **Needs a person**을 봤다고 결정 버튼이 생기는 것은 아니다. 사람의 선택은 2부의 리뷰 페이지에서 연습한다.

근거: [두 예외 카드][src-story], [Quickstart 규칙][src-rules].

### 6. 실행한 Cypher와 결과 행을 펼친다

**Cypher**는 그래프의 정보와 연결을 조회하거나 변경하는 질의 언어다.

- **어디서:** 재계산한 **One rename** 화면의 실행 결과 안내 아래.
- **무엇을 클릭:** **Cypher and returned rows**를 펼친다.
- **화면에 보여야 하는 것:** 실제 실행한 Cypher 문장, 반환 행 수, 결과가 있는 질의의 JSON 행이 보인다. 결과 행에는 `action`, `rule`, `replacement` 같은 값이 있다.
- **뜻:** 화면의 판정이 어떤 그래프 계산에서 나왔는지 확인하는 곳이다. 여기서 보이는 그래프 변경은 브라우저 메모리 안의 계산이며, 프로젝트 문서를 수정하는 작업이 아니다.
- **안 보이면 확인:** 이 항목은 재계산이 성공한 뒤 나타난다. 새로 고쳤다면 **Remove this link and rerun**을 누르고 계산이 끝난 뒤 다시 찾는다. 실험이 끝나면 **Restore the link**로 복원한다.

근거: [질의와 결과 표시][src-live-view], [브라우저 계산][src-live].

### 7. 전체 계획과 한 문장의 근거를 구분한다

**mention**은 문서의 특정 위치에 용어가 실제로 등장한 한 번이다. 같은 단어가 세 곳에 있으면 mention도 세 개다.

- **어디서:** 뷰어 위쪽 탭.
- **무엇을 클릭:** **Change plan**을 누른다. 이어 **One rename**으로 돌아와 한국어 카드의 **Open evidence →**를 누른다.
- **화면에 보여야 하는 것:** **Change plan**에는 언어별 집계와 **Mentions** 목록, **Language**, **Action**, **Rule**, **Document path** 필터가 있다. 한국어 카드에서 연 **Evidence**에는 **Mention in context**, **Aligned source passage**, **Saved evidence path**가 보인다.
- **뜻:** **Change plan**은 “어디를 어떻게 다룰까”를 모아 보여 준다. **Evidence**는 선택한 mention 하나에 대해 “왜 그런 판단을 했을까”를 보여 준다.
- **안 보이면 확인:** **Evidence**에 다른 문장이 보이면 **One rename**의 한국어 카드에서 다시 들어간다. **Saved evidence path**의 노드를 클릭하면 **Node properties**가 바뀌지만, 그 클릭으로 문서 수정 여부를 선택하는 것은 아니다.

근거: [Change plan][src-plan], [Evidence][src-evidence].

### 8. 팀의 표준 이름을 찾아본다

**concept**는 여러 언어의 표현이 함께 가리키는 하나의 뜻이다. `evaluation batch`와 `평가 묶음`은 이 예제에서 같은 concept를 가리킨다.

- **어디서:** 뷰어 위쪽.
- **무엇을 클릭:** **Vocabulary**를 누른다. **Concepts**에서 **evaluation batch**를 선택한다.
- **화면에 보여야 하는 것:** **Concepts**, **Terms**, **Rules**, **Sources**, **Proposals** 하위 탭이 보인다. **Terms by language**에는 `evaluation batch`, `評価バッチ`, `평가 묶음`이 **Preferred**로, `test batch`, `テストバッチ`, `시험 묶음`이 **Deprecated**로 보인다.
- **뜻:** 어떤 뜻에 어떤 언어별 표준 이름을 쓸지 확인하는 보기 화면이다. concept의 뜻과 각 언어의 표기를 함께 관리하기 때문에, 단순히 같은 문자열을 모두 바꾸는 것과 결과가 다르다.
- **안 보이면 확인:** **Dataset**을 **Quickstart**로 맞추고 **Concepts**를 선택한다. 이 탭에는 **Save standard names**가 없다. 표준을 선택·저장하는 화면은 3부의 리뷰 페이지다.

근거: [Vocabulary 코드][src-vocabulary], [Quickstart 용어][src-terms].

### 9. 초안 검사 결과를 읽는다

- **어디서:** 뷰어 위쪽.
- **무엇을 클릭:** **Draft checks**.
- **화면에 보여야 하는 것:** `drafts/clean.md`에는 **No findings.**가 보인다. `drafts/drift.md`에는 **Finding**, **Text**, **Offsets**, **Advice** 열이 있고, 예를 들어 `test batch`에 `Use evaluation batch.`라는 안내가 보인다.
- **뜻:** 예제 초안을 검사해 저장한 결과를 읽는 탭이다. 여기에 내 문서를 붙여 넣어 새 검사를 실행하는 입력창은 없다.
- **안 보이면 확인:** **Quickstart**인지 확인한다. **Kubernetes**에는 배포된 초안 검사 결과가 없어서 **No drafts checked**가 나오는 것이 정상이다.

근거: [Draft checks 렌더링][src-app], [뷰어 데이터 안내][src-web-readme].

### 10. Kubernetes의 실제 문서 사례로 이동한다

- **어디서:** 뷰어 위쪽의 **Dataset**.
- **무엇을 클릭:** **Kubernetes**를 선택한다. 열린 **Change plan**의 **Evidence preview**에서 **Inspect decision →**를 누른다. 이어 **Mention in context**나 **Aligned source passage**의 파일·행 링크를 누른다.
- **화면에 보여야 하는 것:** **One rename** 탭은 사라지고, 사례는 `마스터 → 컨트롤 플레인`으로 바뀐다. 한국어 파일 `content/ko/docs/concepts/storage/persistent-volumes.md`의 66행과 영어 파일 `content/en/docs/concepts/storage/persistent-volumes.md`의 95행이 대응한다. 파일·행 링크는 GitHub의 고정된 snapshot 줄을 새 탭으로 연다.
- **뜻:** Quickstart에서 본 같은 판단 방식을 실제 Kubernetes 문서의 저장된 사례에서도 살펴본 것이다. 현재 Kubernetes 문서를 수정하거나 최신 상태를 실시간으로 검사하는 동작은 아니다.
- **안 보이면 확인:** 주소에 `?data=k8s-current.json.gz`가 있는지 확인한다. 임의의 목록 행 대신 **Evidence preview**에서 들어가야 이 한국어 사례를 바로 찾을 수 있다. 다시 처음부터 연습하려면 **Dataset → Quickstart**를 선택한다.

근거: [Dataset 전환][src-app], [대표 사례 카드][src-plan], [고정 원문 링크][src-ui], [README의 Kubernetes 근거][src-readme].

## 2부. 리뷰 페이지 따라가기 — 터미널 필요

**예상 소요: 8-12분 / 7단계.** 저장소를 내려받았고, 터미널의 현재 위치가 저장소 루트인 상태에서 시작한다. Python 3.10 이상과 `uv`가 필요하다. 이 데모에는 Claude Code나 모델 API key가 필요 없다.

아래 설치·실행 명령은 [README][src-readme]와 [JUDGES][src-judges]의 원문 그대로다. 이 부는 **임시 사본**으로 연습하므로 원본 핸드북 문서를 바꾸지 않는다.

### 1. 설치를 확인하고 로컬 뷰어를 실행한다

- **어디서:** 저장소 루트의 첫 번째 터미널.
- **무엇을 클릭·입력:** 다음 세 줄을 순서대로 실행한다.

```sh
uv sync --frozen
uv run python examples/judge_check.py
uv run python -m http.server 8473 --bind 127.0.0.1 --directory web
```

- **화면에 보여야 하는 것:** 두 번째 명령은 마지막에 **PASS**를 출력한다. 세 번째 명령은 서버를 실행한 채 기다린다. [로컬 뷰어](http://127.0.0.1:8473/)를 열면 1부의 **One rename**이 보인다.
- **뜻:** 첫 명령은 프로젝트 의존성을 설치하고, 두 번째는 예제 판단과 근거를 검사한다. 세 번째는 **뷰어**를 여는 서버이며 리뷰 서버는 다음 단계에서 따로 시작한다.
- **안 보이면 확인:** 현재 폴더에 `README.md`, `pyproject.toml`, `examples/`가 있는지 확인한다. `uv`를 찾지 못하면 README의 [uv 설치 안내](https://docs.astral.sh/uv/)를 따른다. 8473 포트 사용 오류가 나오면 이전에 실행한 같은 뷰어 서버가 있는지 확인한다.

### 2. 임시 핸드북의 리뷰 페이지를 연다

- **어디서:** **두 번째 터미널**, 같은 저장소 루트.
- **무엇을 클릭·입력:** 다음 명령을 실행한 뒤, 출력된 `url` 값 전체를 브라우저 주소창에 붙여 넣는다.

```sh
uv run python examples/quickstart/review_demo.py --no-browser
```

- **화면에 보여야 하는 것:** 주소는 `http://127.0.0.1:<임의 포트>/<임의 토큰>/` 형태다. 브라우저 탭 제목은 **termline · Review decisions**, 페이지의 큰 제목은 **Review documents**다. 단계 표시에서는 **2 · Review documents**가 선택되어 있다.
- **뜻:** `--no-browser`는 페이지를 자동으로 열지 않고 주소를 출력한다. 이 데모는 이미 정해진 예제 용어를 이용해 **문서 변경 검토 단계부터** 시작한다.
- **안 보이면 확인:** `8473` 주소가 아니라 지금 출력된 주소를 열었는지 확인한다. 포트 뒤의 임의 문자열도 포함해야 한다. 이 데모에 **Save standard names**가 없는 것은 정상이며, 그 버튼은 3부의 표준 선택 카드에서 다룬다.

근거: [review_demo.py][src-demo], [리뷰 주소 생성][src-server], [화면 제목과 단계][src-review].

### 3. 자동 변경 목록에서 한국어 행을 찾는다

- **어디서:** **Review documents** 위쪽의 접힌 목록.
- **무엇을 클릭:** 숫자가 붙은 **renamed automatically**를 펼친다. 그 안에서 `docs/ko/evaluation.md · line 3` 행을 찾는다.
- **화면에 보여야 하는 것:** **Before**에는 `시험 묶음을 준비하고 기준 답안을 첨부한다.`, **After**에는 `평가 묶음을 준비하고 기준 답안을 첨부한다.`가 보인다. 그 행에 **Why**와 **Keep this one instead**가 있다.
- **뜻:** 엔진이 자동으로 바꿔도 된다고 분류한 문장도 사람이 근거를 확인하고 예외를 선택할 수 있다. 아직 문서 본문에 적용한 결과는 아니다.
- **안 보이면 확인:** 사유별 내부 목록도 펼쳐져 있는지 확인한다. **Withhold translation links**가 켜져 있으면 끈다. 리뷰 페이지에서 이 스위치를 켠 상태는 비교용 화면이라 결정 버튼들이 숨겨진다.

근거: [자동 판정 목록과 비교 모드][src-review], [JUDGES의 리뷰 순서][src-judges].

### 4. 한국어 행의 근거를 읽는다

- **어디서:** 방금 찾은 한국어 행.
- **무엇을 클릭:** **Why**를 펼친 뒤, 그 안의 **Show graph path**도 펼친다.
- **화면에 보여야 하는 것:** **Korean sentence**와 **English source passage**가 함께 보인다. 영어 원문은 `Prepare an evaluation batch and attach a reference answer.`다. **Show graph path**에는 판단 근거 경로가 텍스트로 나온다.
- **뜻:** 1부의 **Evidence**와 같은 질문, 즉 “이 문장을 왜 바꿀 수 있나”에 답하는 부분이다. 이 리뷰 페이지의 **Show graph path**는 텍스트 근거이며, 뷰어의 그래프 그림과 표시 방식이 다르다.
- **안 보이면 확인:** 다른 행의 **Why**를 열지 않았는지 확인한다. **Show graph path**는 **Why** 안에 있으며, 처음 펼칠 때 서버에서 근거를 읽어 온다. 두 번째 터미널의 데모가 실행 중이어야 한다.

근거: [Why와 근거 경로 표시][src-review], [근거 응답][src-server].

### 5. 한국어 문장 하나만 원래대로 유지하도록 선택한다

- **어디서:** 같은 한국어 행. 이름 입력란이 보이면 페이지 위쪽도 확인한다.
- **무엇을 클릭:** **Your name for these decisions**가 보이면 이름을 입력하고 **Use this name**을 누른다. 그다음 한국어 행의 **Keep this one instead**를 누른다.
- **화면에 보여야 하는 것:** **Decision saved.** 안내가 나온다. 한국어 행이 **kept**의 **Earlier passage decision** 묶음으로 이동하고, `A reviewer chose to keep this passage unchanged.`라는 설명이 보인다.
- **뜻:** `평가 묶음`이라는 표준 자체를 취소한 것이 아니라, 이 위치의 원문을 유지하라는 사람의 결정을 저장했다. 이 데모에서는 임시 사본의 판단 기록만 바뀐다.
- **안 보이면 확인:** `Enter your name to save these decisions.`가 나오면 이름부터 저장한다. **renamed automatically**에서 행이 사라졌다면 **kept**를 확인한다. 결정을 다시 고를 때는 저장된 행의 **Edit decision**을 이용한다.

근거: [유지 버튼·결정 저장·이름 입력][src-review].

### 6. 불확실한 pilot 문장을 보류한다

- **어디서:** 같은 리뷰 페이지의 미결 문장 카드. `docs/en/release.md · line 3`을 찾는다.
- **무엇을 클릭:** `Inspect the pilot test batch with its owner.`가 있는 카드의 **Decide later**.
- **화면에 보여야 하는 것:** 그 카드에 **Left for later**가 붙고, 다음 미결 카드로 초점이 이동한다. 다음 카드가 없다면 **Finish document review**로 초점이 이동한다.
- **뜻:** 변경이나 유지를 확정하지 않고 미결 상태로 남긴 것이다. 실제 프로젝트에서는 다음 리뷰에서 다시 다루지만, 이 임시 데모의 상태는 종료 후 보존되지 않는다.
- **안 보이면 확인:** 초점이 이동해 카드를 놓쳤다면 위로 스크롤해 pilot 문장을 다시 찾는다. 이미 결정을 저장한 카드에는 **Decide later**가 없으므로, 아직 미결인 pilot 카드를 선택한다.

근거: [보류 동작][src-review], [pilot 문장][src-pilot], [사람 확인 규칙][src-rules].

### 7. 데모를 종료한다

- **어디서:** 리뷰 데모를 실행한 **두 번째 터미널**.
- **무엇을 클릭·입력:** `Ctrl-C`를 누른다. 첫 번째 터미널의 로컬 뷰어도 종료하려면 그 터미널에서 별도로 `Ctrl-C`를 누른다.
- **화면에 보여야 하는 것:** 데모가 끝나고 터미널 프롬프트로 돌아온다. 브라우저에 이미 그려진 화면은 남을 수 있지만, 새로 고치면 종료된 리뷰 주소로 다시 접속할 수 없다.
- **뜻:** 임시 핸드북 사본과 그 안의 연습 결정을 정리한다. 저장소의 `examples/quickstart` 원본 문서는 그대로다.
- **안 보이면 확인:** 뷰어 서버가 아니라 리뷰 데모를 실행한 터미널에 `Ctrl-C`를 보냈는지 확인한다. 다시 연습하려면 2단계 명령을 실행하고 새로 출력된 주소를 연다.

이 데모는 JUDGES의 순서대로 여기서 끝낸다. 실제 프로젝트에서 쓰는 **Finish document review**도 본문 적용 버튼은 아니다. 3부에서 채팅의 최종 승인과 연결한다.

근거: [임시 사본 생성과 정리][src-demo], [JUDGES의 종료 안내][src-judges].

## 3부. 내 프로젝트에서 `/termline:start`를 쓰면

**예상 소요: 10-15분 / 준비 1단계와 본 흐름 3단계.** 문서 수와 선택할 용어 수에 따라 더 걸릴 수 있다.

이 부는 **Claude Code marketplace plugin 방식**을 사용한다. 실제 프로젝트 문서를 읽으므로 Quickstart의 한국어 문장이나 pilot 카드가 그대로 나오는 것은 아니다.

### 준비. Claude Code에 plugin을 설치한다

- **어디서:** 내 프로젝트를 연 Claude Code 채팅. 아래 명령은 일반 셸에 입력하는 명령이 아니다.
- **무엇을 클릭·입력:** README에 나온 다음 명령을 입력한다. 설치한 뒤 `/reload-plugins`를 실행한다.

```text
/plugin marketplace add junjunjunbong/termline
/plugin install termline@termline
```

- **화면에 보여야 하는 것:** Claude Code에서 `/termline:start`, `/termline:review`, `/termline:rename` 명령을 사용할 수 있게 된다.
- **뜻:** 이제 내 프로젝트에서 용어 선택과 문서 검토 흐름을 시작할 수 있다. `uv`는 Claude Code가 사용하는 PATH에서도 실행 가능해야 한다.
- **안 보이면 확인:** 설치 뒤 `/reload-plugins`를 실행했는지 확인한다. 별도의 project installation을 이미 사용 중이면 명령 이름이 `/termline-start`처럼 하이픈 형태일 수 있다. README는 두 설치 방식을 대안으로 안내하며, 같은 프로젝트에 두 hook 구성을 중복 활성화하지 않도록 안내한다.

근거: [README의 plugin 설치와 project installation 구분][src-readme].

### 1. 용어 찾기

- **어디서:** 내 프로젝트의 Claude Code 채팅.
- **무엇을 클릭·입력:** `/termline:start`를 입력한다. 이 단계에서 브라우저 버튼을 누를 필요는 없다.
- **화면에 보여야 하는 것:**

  - **채팅에서 일어나는 일:** Claude가 프로젝트를 필요한 경우 초기화하고 Markdown을 스캔한다. 읽은 문서를 바탕으로 같은 뜻의 여러 표기, 같은 이름의 서로 다른 뜻, 새로운 용어를 찾아 리뷰 후보를 준비한다.
  - **브라우저에서 일어나는 일:** 이 단계 자체에서는 아직 리뷰 페이지를 열지 않는다. 1부의 뷰어 데이터를 내 프로젝트 데이터로 교체하는 것도 아니다.

- **뜻:** 1부에서 완성된 예제로 보았던 용어와 판단 재료를, 이번에는 내 프로젝트의 실제 문서에서 준비한다. Claude는 실제 문서에 확인된 표현을 근거로 제안한다.
- **안 보이면 확인:** Claude Code를 원하는 프로젝트에서 열었는지 확인한다. 스캔 결과의 읽은 문서와 제외된 파일을 확인한다. `/termline:start [folder]`의 폴더 인수를 썼다면 그 폴더가 의도한 대상인지 확인한다.

근거: [start의 Find the terms][src-start].

### 2. 표준 고르기

- **어디서:** 채팅이 알려 준 로컬 리뷰 페이지. 브라우저 탭 제목은 **termline · Review decisions**다.
- **무엇을 클릭·입력:** 같은 뜻의 여러 표기를 묶은 카드가 있다면, 각 언어에서 표준 이름을 선택하고 **Save standard names**를 누른다. 직접 적으려면 **Write my own**, 미루려면 **Decide later**를 선택한다. 필요한 선택을 마치면 **Finish term choices**를 누르고 채팅으로 돌아와 완료했다고 알린다.
- **화면에 보여야 하는 것:**

  - **채팅에서 일어나는 일:** Claude가 후보마다 제안과 이유를 준비하고 리뷰 URL을 알려 준다. 표준 선택을 마치면 저장된 결과를 확인하고 같은 `/termline:start` 안에서 문서 검토로 이어 간다.
  - **브라우저에서 일어나는 일:** 큰 제목은 **Choose your first terms**이며 **1 · Choose terms** 단계다. 같은 뜻의 여러 표기 카드에는 **Same concept, several names**와 언어별 선택이 보인다. 저장 후에는 선택한 이름이 표시된다.

- **뜻:** 1부의 **Vocabulary**에서 보았던 “이 뜻은 이 이름으로 부른다”는 약속을 여기서 정한다. **Save standard names**는 용어 데이터를 저장하지만, 문서 본문을 일괄 수정하지 않는다.
- **안 보이면 확인:** 새로 고를 카드가 없으면 빈 표준 선택 페이지를 열지 않고 문서 검토로 넘어가는 것이 정상이다. **Save standard names**는 같은 뜻의 여러 표기 카드에만 있다. 이름의 뜻을 나누는 카드나 새 용어 카드에서는 그 카드에 맞는 선택을 사용한다. 이름 입력을 요청받으면 2부와 같이 **Your name for these decisions**와 **Use this name**을 이용한다.

이어서 문서를 검토하려고 `/termline:review`를 새로 입력할 필요는 없다. 표준을 고른 뒤에도 같은 start 흐름이 계속된다.

근거: [start의 Choose the standards][src-start], [표준 선택 카드와 종료 버튼][src-review].

### 3. 문서 변경을 검토하고, 채팅에서 최종 승인한다

**diff**는 저장하기 전에 확인하는 문서의 변경 전후 차이다.

- **어디서:** 채팅이 이어서 알려 준 문서 리뷰 페이지, 그다음 Claude Code 채팅.
- **무엇을 클릭·입력:** 2부처럼 **renamed automatically → Why**에서 근거를 확인한다. 자동 변경의 예외는 **Keep this one instead**로 유지한다. 미결 카드에서는 **A, keep**, **B, change**, **Write my own**, **Decide later** 중 맞는 선택을 한다. **Write my own**으로 문구를 입력했다면 **Save wording**으로 저장한다. 검토를 마치면 **Finish document review**를 누르고 채팅으로 돌아와, 제시된 정확한 diff에 동의할 때 “예”라고 답한다.
- **화면에 보여야 하는 것:**

  - **채팅에서 일어나는 일:** Claude가 선택된 표준으로 문서 미리보기를 준비한다. 브라우저 검토를 마치면 파일별 변경 전후와 유지할 부분을 보여 주고 명시적인 승인을 요청한다. 승인 후에는 적용된 파일의 diff 요약을 보여 준다.
  - **브라우저에서 일어나는 일:** **Review documents**와 **2 · Review documents**가 보인다. 2부와 같은 종류의 자동 판단 목록, 문장 카드, **Why**가 나타난다. **Finish document review** 뒤에는 **3 · Approve the diff** 단계로 넘어가며, 변경이 있으면 `Return to chat to inspect and approve the exact diff.`라는 안내가 나온다.

- **뜻:** 브라우저에서 표준이나 문장별 결정을 저장하는 것과, 문서 본문을 쓰는 것은 다른 단계다. **문서 본문은 마지막 채팅에서 현재 diff를 승인한 뒤 바뀐다.**
- **안 보이면 확인:** 선택할 항목도 변경할 내용도 없으면 적용할 내용이 없다고 끝날 수 있다. 자동 변경만 있어도 예외를 확인할 수 있도록 문서 리뷰 페이지가 열린다. 뜻을 나누는 카드에서는 A·B가 이름 선택일 수 있으므로 **A, keep**·**B, change**가 항상 나온다고 가정하지 않는다. 미리보기 뒤에 문서나 결정이 달라졌다면 새 미리보기와 재확인이 필요하다.

근거: [start의 Review the document updates][src-start], [문서 카드와 Finish 동작][src-review], [현재 미리보기에 대한 적용 검사][src-review-py].

### 다음에 어떤 명령을 쓸까?

| 하고 싶은 일 | 입력할 명령 | 시작점 |
|---|---|---|
| 프로젝트의 용어를 처음 찾고 표준을 정한다. | `/termline:start [folder]` | 용어 찾기 → 표준 선택 |
| 쌓인 제안·미등록 번역 표기·보류 항목과 문서의 용어를 다시 검토한다. | `/termline:review [file or folder]` | 현재 프로젝트의 열린 질문 점검 |
| 바꿀 이름을 이미 정했다. | `/termline:rename <old> -> <new> [language]` | 새 표준 이름과 결정자 기록 |

대괄호는 선택 인수, `<old>`와 `<new>`는 넣을 이름을 뜻한다. 세 명령은 모두 필요한 문서 검토를 거쳐 마지막 채팅의 diff 승인으로 이어진다. `rename`도 이름 변경 결정을 먼저 기록하고, 문서 본문은 최종 승인 후에 쓴다.

근거: [start][src-start], [review][src-review-command], [rename][src-rename].

## 시연 후 답할 수 있어야 하는 질문 5개

### 1. “`/termline:start`를 실행하면 지금 보여 준 GitHub Pages 화면이 열리나요?”

**모범 답안:** 아니요. GitHub Pages는 예제 데이터를 보는 뷰어입니다. start는 내 프로젝트를 읽고 필요한 로컬 리뷰 페이지를 엽니다. 두 화면은 역할과 데이터가 다릅니다.

### 2. “같은 옛 이름인데 왜 한국어 문장은 바꾸고 `--test-batch`는 남기나요?”

**모범 답안:** 한국어 문장은 연결된 영어 원문이 새 이름을 쓰므로 변경 근거가 있습니다. `--test-batch`는 프로그램의 고정 옵션 표기라 유지합니다. 문서의 각 위치와 문맥을 따로 판단합니다.

### 3. “번역 연결이 실제로 판단에 영향을 준다는 것을 어떻게 보여 주나요?”

**모범 답안:** 한국어 카드에서 **Remove this link and rerun**을 누르면 **Renamed automatically**가 **Needs a person**으로 바뀝니다. **Restore the link**로 복원하면 다시 자동 변경이 됩니다. **Cypher and returned rows**에서 실행한 계산도 볼 수 있습니다.

### 4. “자동 판단이 틀렸거나 아직 판단하기 어렵다면 어떻게 하나요?”

**모범 답안:** 리뷰 페이지에서 **Why**로 근거를 보고, 자동 변경의 예외는 **Keep this one instead**로 유지합니다. 미결 문장은 **Decide later**로 남깁니다. 보류는 영구적인 유지 결정이 아닙니다.

### 5. “어느 순간 실제 문서가 바뀌나요? 저장 버튼을 누르면 바로 바뀌나요?”

**모범 답안:** 표준과 문장별 선택은 리뷰 중 저장됩니다. 문서 본문은 **Finish document review** 뒤 채팅에서 정확한 diff를 확인하고 “예”라고 승인해야 바뀝니다. 뷰어는 문서를 쓰지 않고, 2부 데모는 임시 사본으로 연습합니다.

답안 근거: [README][src-readme], [Story][src-story], [리뷰 화면][src-review], [start의 최종 승인][src-start].

## 용어집

| 용어 | 쉬운 뜻 | 이번 실습의 예 |
|---|---|---|
| concept | 여러 언어의 표현이 함께 가리키는 하나의 뜻. | 한 번의 평가에서 함께 채점하는 예제 묶음. |
| mention | 문서의 특정 위치에 용어가 등장한 한 번. | `ko/evaluation.md` 3행의 `시험 묶음`. |
| passage | 용어의 맥락을 담는 문장이나 문단 구간. | `시험 묶음을 준비하고 기준 답안을 첨부한다.` |
| translation link | 번역 passage와 대응하는 원문 passage를 잇는 연결. | 한국어 준비 문장과 영어 `Prepare an evaluation batch…` 문장의 연결. |
| plan | 관련 mention들의 변경·유지·사람 검토 판정을 모은 변경 계획. | **Change plan**의 목록. |
| verdict | mention 하나에 내린 판정. | `rename`, `keep`, `review`. 다른 뜻을 가리켜 유지하는 `unrelated`도 있다. |
| Cypher | 그래프의 정보와 연결을 조회하거나 변경하는 질의 언어. | **Cypher and returned rows**에 보이는 계산과 반환 행. |
| diff | 저장 전에 확인하는 문서의 변경 전후 차이. | 채팅에서 보는 `시험 묶음 → 평가 묶음`. |

정의 근거: [데이터 구조][src-contract], [엔진 설명][src-engine], [최종 변경 승인][src-start].

[base]: https://github.com/junjunjunbong/termline/tree/0212042b69e4e79f6d9270f8193ef6e326f95498
[viewer]: https://junjunjunbong.github.io/termline/
[src-readme]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/README.md
[src-judges]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/JUDGES.md
[src-web-readme]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/web/README.md
[src-app]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/web/app.js
[src-index]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/web/index.html
[src-story]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/web/story.js
[src-live]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/web/live.js
[src-live-view]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/web/live_view.js
[src-plan]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/web/plan.js
[src-evidence]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/web/evidence.js
[src-ui]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/web/ui.js
[src-vocabulary]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/web/vocabulary.js
[src-review]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/termline/review.html
[src-review-py]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/termline/review.py
[src-server]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/termline/review_server.py
[src-start]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/plugin/commands/start.md
[src-review-command]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/plugin/commands/review.md
[src-rename]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/plugin/commands/rename.md
[src-demo]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/examples/quickstart/review_demo.py
[src-ko]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/examples/quickstart/docs/ko/evaluation.md
[src-en]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/examples/quickstart/docs/en/evaluation.md
[src-pilot]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/examples/quickstart/docs/en/release.md
[src-rules]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/examples/quickstart/vocab/rules.csv
[src-terms]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/examples/quickstart/vocab/terms.csv
[src-contract]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/docs/CONTRACT.md
[src-engine]: https://github.com/junjunjunbong/termline/blob/0212042b69e4e79f6d9270f8193ef6e326f95498/docs/ENGINE.md
