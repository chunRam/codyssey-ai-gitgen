# codyssey-ai-gitgen

Git 변경 사항(`git status`, `git diff`)을 읽고 AI(**코디세이**, **Google Gemini**, **OpenRouter**)로 **커밋 메시지**와 **PR 제목/본문 초안**을 만들어 주는 터미널 도구입니다.

- 생성 결과는 **초안**입니다. 터미널에 출력만 하고 `git commit`, `git push`, PR 생성은 하지 않습니다. 내용을 검토한 뒤 직접 복사해서 쓰세요.
- 표준 라이브러리만 사용하므로 `pip install`이 필요 없습니다.

```
git status / git diff 수집 → (safe-mode) 마스킹·전송량 제한 → AI API 호출 (Codyssey / Gemini / OpenRouter)
  → 형식 검증 (위반 시 1회 재요청 → 후처리) → 구분선으로 나눠 출력
```

---

## 1. 설치와 오프라인 시연

Python 3.10 이상과 Git 2.28 이상을 준비합니다. 이미 이 폴더를 받았다면 추가 설치가 필요 없습니다. `B4-1`에서 터미널을 열었다면 아래 첫 줄부터 실행하세요. 이미 `B3-2` 안에 있다면 첫 줄을 건너뜁니다.

```bash
cd codyssey/projects/B3-2
python3 --version
git --version
python3 -B main.py commit --help
python3 -B demo.py
python3 -B -m unittest -v
```

- **평가 연습은 위 명령만 사용합니다.** 키가 필요 없습니다. `-B`는 Python 캐시 파일 생성을 막습니다. 테스트 마지막에 `OK`가 나오면 성공입니다.
- `demo.py`는 이 폴더 안에 임시 Git 저장소를 만들고, 빈 목록의 평균을 구할 때 0을 돌려주는 예제를 추가합니다. 실제 Git 명령과 CLI를 사용하며 예제 커밋은 임시 저장소에만 남겼다가 종료 시 함께 삭제합니다.
- HTTP 전송을 가로채 준비된 **모의 응답**을 반환합니다. 화면의 요청 수는 모의 요청 횟수이며 토큰 수 0은 미측정을 뜻합니다. `64`와 `256`의 본문 차이는 예제에서 지정한 것으로, 실제 모델의 출력 차이는 검증하지 않았습니다.
- [평가 시연 순서와 18개 문항별 설명](평가시연.md)에서 확인할 화면과 코드 위치를 볼 수 있습니다.

기존 저장소 주소는 [codyssey-ai-gitgen](https://github.com/chunRam/codyssey-ai-gitgen)입니다. 이 작업본의 변경 사항과 시연 파일은 원격에 올리지 않았으므로 로컬 폴더에서 실행하세요.

## 2. 실제 API용 환경변수 설정

**여기부터는 실제 연동용 설명입니다.** `main.py commit`과 `main.py pr`은 변경과 키가 있으면 외부로 요청합니다. 전송 허가와 요금을 먼저 확인하세요. 시연 중에는 설정할 필요가 없습니다.

[코디세이 API 콘솔](https://usr.codyssey.kr/public-api-console)의 **OpenAI 호환** 키를 `CODYSSEY_API_KEY`로 설정합니다. 셸 환경변수 또는 `main.py`와 같은 디렉터리의 `.env`에 아래 형식으로 저장할 수 있습니다. 같은 이름이면 셸 값이 우선합니다. 다른 저장소에서 실행하더라도 그 저장소의 `.env`를 읽지 않습니다.

```dotenv
CODYSSEY_API_KEY=발급받은키
```

`LLM_API_KEY`는 자동으로 사용하지 않습니다. 코디세이의 Anthropic 호환 키는 지원하지 않습니다. 코디세이 요청은 `https://copa.codyssey.kr/v1/chat/completions`로 보냅니다. 다른 공급자로 자동 재시도하지 않습니다.

Gemini는 `GEMINI_API_KEY`, OpenRouter는 `OPENROUTER_API_KEY`를 사용합니다. [Gemini 키 관리](https://aistudio.google.com/apikey) 또는 [OpenRouter 키 관리](https://openrouter.ai/settings/keys)에서 발급받은 키 중 하나를 사용합니다. 아래는 macOS 기본 셸인 zsh에서 값을 화면과 명령 기록에 남기지 않고 입력하는 예시입니다.

```zsh
read -rs 'GEMINI_API_KEY?Gemini 키 입력 후 Enter를 누르세요 '
printf '\n'
export GEMINI_API_KEY
[[ -n "$GEMINI_API_KEY" ]] && echo "설정됨"
```

OpenRouter는 위 변수명을 `OPENROUTER_API_KEY`로 바꿉니다. 사용 후에는 해당 터미널에서 `unset GEMINI_API_KEY` 또는 `unset OPENROUTER_API_KEY`로 지울 수 있습니다. 키를 소스, Git에 올릴 파일, `--context`에 넣지 마세요.

**어떤 공급자를 쓰나요?** `--provider`로 정합니다. 기본값 `auto`는 키가 설정된 공급자를 **codyssey → gemini → openrouter 순서**로 찾아 씁니다.

```bash
python3 main.py commit --provider codyssey --safe-mode  # 코디세이 전용, 기본 gpt-5.4-mini
python3 main.py commit                          # auto: 등록된 키에 따라 자동 선택
python3 main.py commit --provider openrouter    # OpenRouter 강제
python3 main.py commit --provider openrouter --model nvidia/nemotron-3-super-120b-a12b:free   # 다른 무료 모델
```

**OpenRouter는 무료 모델만 허용합니다.** 과금을 막기 위해 이름이 `:free`로 끝나지 않는 모델은 요청을 보내기 전에 거절합니다.
- 기본 모델: `nvidia/nemotron-3-ultra-550b-a55b:free` (코드 기본값이며 현재 제공 여부는 미확인)
- 무료 모델 목록: https://openrouter.ai/models?max_price=0
- JSON 구조 강제를 지원하지 않는 모델도 있어서, 프롬프트에 JSON 형식을 지시하고 답변에서 JSON 부분만 뽑아 씁니다.

## 3. 실행 방법

**커밋/PR을 만들 Git 프로젝트의 루트 디렉토리에서** 실행합니다. 하위 폴더에서 실행하면 루트로 이동하라는 안내가 나옵니다.

```bash
# B3-2 폴더에서 실행 파일의 위치를 먼저 기억합니다.
GITGEN="$PWD/main.py"
# 실제 대상 저장소 경로로 바꾸세요. 이동에 실패하면 요청을 실행하지 않습니다.
if cd ~/my-project; then
    python3 "$GITGEN" commit --safe-mode
    python3 "$GITGEN" pr --safe-mode --base main
fi
```

### 명령

| 명령 | 사용하는 변경 범위 |
|---|---|
| `commit` | `git add`로 staged된 변경이 있으면 **staged만**, 없으면 working tree 변경 전체 |
| `pr` | 기준 브랜치에서 갈라진 뒤 현재 브랜치에 쌓인 변경(`git diff <base>...HEAD`). 비어 있으면 working tree 변경 |

### 옵션 (commit / pr 공통)

| 옵션 | 기본값 | 설명 |
|---|---|---|
| `--provider` | `auto` | AI 공급자: `auto`, `codyssey`, `gemini`, `openrouter` |
| `--model` | codyssey: `gpt-5.4-mini`<br>gemini: `gemini-2.5-flash`<br>openrouter: `nvidia/nemotron-3-ultra-550b-a55b:free` | 사용할 모델 (openrouter 는 `:free` 모델만) |
| `--temperature` | `0.3` | 0.0~2.0. 낮을수록 매번 비슷한 결과, 높을수록 표현이 다양해짐 |
| `--max-tokens` | `2048` | 응답 최대 토큰 수 (추론 토큰 포함) |
| `--thinking-budget` | `0` | 추론 토큰 예산(gemini-2.5 계열, OpenRouter 추론 모델). `0`=끔, `-1`=모델이 자동 결정 |
| `--context` | (없음) | 변경 이유 등 diff만으로 알 수 없는 맥락 |
| `--safe-mode` | 꺼짐 | 민감정보 마스킹 + diff 전송량 제한 ([6. 민감정보 대응](#6-민감정보-대응-safe-mode) 참고) |
| `--base` (pr 전용) | `main` | 비교 기준 브랜치 |

### 사용 예시

다음 명령은 대상 저장소 루트에 `main.py`가 있다고 가정합니다. 다른 저장소에서 사용한다면 위와 같이 `main.py`를 `"$GITGEN"`으로 바꾸세요. 아래 옵션 예시는 필요한 것 하나만 선택해서 사용하세요.

```bash
# 변경한 파일을 staged 한 뒤 커밋 메시지 생성
git add calc.py
python3 main.py commit

# 민감정보를 가리고 전송
python3 main.py commit --safe-mode

# 변경 이유를 알려주고 PR 초안 생성
python3 main.py pr --safe-mode --context "사용자 피드백: 종료 시 인사가 없어 어색하다는 의견"

# 기준 브랜치가 develop 인 경우
python3 main.py pr --base develop

# 파라미터 조정
python3 main.py commit --temperature 0.0 --max-tokens 4096
python3 main.py --help
python3 main.py commit --help
```

---

## 4. 출력 예시

기존 README의 실행 사례를 현재 표시 형식에 맞춰 정리했습니다. 이번 로컬 검증에서 새로 받은 실서비스 응답은 없습니다. 모의 시연 예시는 [평가시연.md](평가시연.md)를 참고하세요.

### 커밋 메시지 (`commit`)

AI의 첫 답이 규칙(본문 불릿 2개 이하)을 어겨서, 위반 내용을 알려주고 1회 재요청한 사례입니다.

```text
$ python3 main.py commit --safe-mode
[INFO] 설정: provider=auto, model=(공급자 기본값), temperature=0.3, max_tokens=2048, thinking_budget=0, safe_mode=True
[INFO] Git status 수집 완료: 3개 파일 변경 감지
          A formatter.py
          M main.py
          M prompts.py
[INFO] Git diff 수집 완료: 357줄 (staged)
[SAFE] 마스킹 대상 없음
[SAFE] 전송량 제한: 파일 0개, 157줄 제외 (최대 10개 파일 / 200줄)
[SAFE] AI 전송 예정 diff: 200줄
[INFO] AI API 요청 중... (provider=gemini, model=gemini-2.5-flash)
[INFO] 토큰 사용량: 입력 2841 / 출력 87 / 추론 0 (finishReason=STOP)
[CHECK] 규칙 위반 1건:
         - 본문 불릿이 3개입니다. 핵심 변경 2개 이내로 줄여야 합니다.
[INFO] 위반 내용을 알려주고 1회 재요청합니다.
[INFO] AI API 요청 중... (provider=gemini, model=gemini-2.5-flash)
[INFO] 토큰 사용량: 입력 2986 / 출력 68 / 추론 0 (finishReason=STOP)
[CHECK] 형식 검증 통과
[INFO] AI API 호출 횟수: 2회 (최대 2회)
[DONE] 커밋 메시지 생성 완료

--- Commit Message ---
feat: 커밋/PR 메시지 검증 및 후처리 기능 추가

- formatter.py 에 커밋/PR 메시지 형식 검증 및 후처리 로직을 추가
- main.py 에서 formatter 모듈을 사용하여 AI 응답을 검증하고 필요한 경우 수정하도록 변경
----------------------------------------
```

### PR 제목/본문 (`pr`)

```text
$ python3 main.py pr --safe-mode --context "사용자 피드백: 프로그램 종료 시 인사가 없어 어색하다는 의견"
[INFO] 설정: provider=auto, model=(공급자 기본값), temperature=0.3, max_tokens=2048, thinking_budget=0, safe_mode=True
[INFO] 현재 브랜치: feature/farewell (기준: main)
[INFO] Git status 수집 완료: 1개 파일 변경 감지
          M hello.py
[INFO] Git diff 수집 완료: 10줄 (main...HEAD)
[SAFE] 마스킹 대상 없음
[SAFE] AI 전송 예정 diff: 10줄
[INFO] AI API 요청 중... (provider=gemini, model=gemini-2.5-flash)
[INFO] 토큰 사용량: 입력 595 / 출력 89 / 추론 0 (finishReason=STOP)
[CHECK] 형식 검증 통과
[INFO] AI API 호출 횟수: 1회 (최대 2회)
[DONE] PR 초안 생성 완료

--- PR Title ---
feat: 작별 인사 기능 추가
----------------------------------------

--- PR Body ---
## Why
- 프로그램 종료 시 인사가 없어 어색하다는 사용자 피드백이 있었다

## What
- hello.py 에 bye 함수를 추가하여 작별 인사를 출력한다

## How to Test
- bye 함수를 호출하여 '안녕히 가세요, {name}님' 메시지가 출력되는지 확인한다
----------------------------------------
```

### 변경 사항이 없을 때

```text
$ python3 main.py commit
[INFO] 변경 사항이 없습니다. 커밋 메시지를 생성하지 않고 종료합니다.
```
AI를 호출하지 않으므로 비용이 들지 않습니다.

### 오류 예시

오류는 `[ERROR] 원인`과 가능한 경우 `[HINT] 해결 방법`을 출력하고, 0이 아닌 종료 코드로 끝납니다.

```text
[ERROR] API Key 환경변수가 설정되지 않았습니다. (GEMINI_API_KEY 또는 OPENROUTER_API_KEY)
[HINT] 예) export GEMINI_API_KEY="YOUR_KEY"  또는  export OPENROUTER_API_KEY="YOUR_KEY"

[ERROR] 현재 디렉토리는 Git 저장소가 아닙니다.
[HINT] git init 으로 초기화된 프로젝트 루트에서 실행하세요.

[ERROR] API Key 가 유효하지 않습니다 [HTTP 400]
[HINT] GEMINI_API_KEY 의 키가 삭제·만료되었거나 잘못 입력되었을 수 있습니다. https://aistudio.google.com/apikey 에서 사용 중인 키를 확인하거나 재발급하세요.

[ERROR] API Key 가 유효하지 않습니다 [HTTP 401]
[HINT] OPENROUTER_API_KEY 값을 확인하거나 키를 재발급하세요.

[ERROR] AI 서버 오류입니다 [HTTP 503]
[HINT] 서버 측 문제입니다. 잠시 후 다시 시도하세요.
```

| 종료 코드 | 의미 |
|---|---|
| `0` | 정상 종료 (초안 생성 완료, 또는 변경 사항 없음) |
| `1` | 실행 오류 (Git 저장소 아님, API Key 없음, API 호출 실패 등) |
| `2` | 사용법 오류 (없는 명령, 범위를 벗어난 옵션 값 등) |

---

## 5. 출력 형식 규칙과 검증

AI의 답을 그대로 쓰지 않고 아래 규칙으로 검사합니다.

| 대상 | 규칙 |
|---|---|
| 커밋 제목 | `<type>: <요약>` 한 줄. 50자 이내 권장(넘으면 경고), **최대 72자** |
| 커밋 본문 | 선택 사항. 작성 시 핵심 변경 불릿 1~2개. 파일명 언급은 프롬프트로 요청하고 사람이 확인 |
| PR 제목 | `<type>: <요약>` 한 줄, **최대 80자** |
| PR 본문 | `## Why` / `## What` / `## How to Test` 섹션 필수, **섹션마다 불릿 1개 이상** |

`type`은 `feat`, `fix`, `docs`, `refactor`, `test`, `chore`, `style`, `perf` 중 하나입니다.

**규칙을 어기면**
1. 이전 답과 위반 내용을 함께 보내 **1회 재요청**합니다.
2. 그래도 어기면 긴 제목은 가능하면 단어 경계에서 자르고 커밋 본문은 앞의 2개 불릿만 남깁니다.
3. 다시 검사한 뒤 제목이나 필수 PR 불릿이 없으면 `[ERROR]`와 종료 코드 1을 반환합니다. 커밋 제목이 51~72자이면 권장 길이 경고와 함께 출력합니다. 통신 오류나 토큰 한도로 끊긴 답변은 자동 재요청하지 않습니다.

---

## 6. 민감정보 대응 (safe-mode)

`git diff`는 **선택한 외부 AI 서비스(코디세이, Gemini, OpenRouter)로 전송**됩니다. diff에 API Key나 개인정보가 섞여 있으면 그대로 외부로 나갈 수 있습니다.

`--safe-mode`를 켜면 전송 전에 다음을 적용합니다. 마스킹 대상에는 diff, 파일 경로, 브랜치, 비교 범위, 변경 이유와 재요청에 포함되는 이전 답변이 들어갑니다.

| 정책 | 내용 |
|---|---|
| (A) 마스킹 | API Key 형태의 토큰(Google `AIza…`/`AQ.…`, 코디세이·OpenAI·OpenRouter `sk-…`, GitHub `ghp_…`, AWS `AKIA…`, Slack `xox…`)과 이메일 주소를 `[MASKED:종류]`로 바꿈 |
| (B) 전송량 제한 | diff를 **최대 10개 파일, 200줄**까지만 전송하고 나머지는 생략 |

```text
# 원래 diff                                   # AI 에 전송되는 diff
+API_KEY = "AIzaSyD...(생략)"          →      +API_KEY = "[MASKED:GOOGLE_API_KEY]"
+ADMIN_EMAIL = "admin@corp.com"        →      +ADMIN_EMAIL = "[MASKED:EMAIL]"
```

```text
[SAFE] 민감정보 2건 마스킹: GOOGLE_API_KEY 1, EMAIL 1
[SAFE] 전송량 제한: 파일 6개, 497줄 제외 (최대 10개 파일 / 200줄)
```

**안전 모드 비교**는 `python3 -B -m unittest -v test_gitgen.LocalCLI.test_safe_mode_on_off_including_retry test_gitgen.Rules.test_safe_limits_and_patterns`로 재현합니다. 실제 전송 없이 요청 본문과 제한 함수를 검사합니다.

| 합성 입력 | 끔 | 켬 |
|---|---|---|
| 파일명·브랜치·변경 이유·본문의 `demo@example.test` | 경고 후 원문 유지 | `[MASKED:EMAIL]`로 치환 |
| 파일 11개, 각 21줄 | 231줄 | 앞 10개 파일에서 최대 200줄 유지, 총 31줄 생략 |

- safe-mode를 켜지 않아도 의심 패턴이 보이면 `[WARN] ... --safe-mode 사용을 권장합니다`라고 경고합니다.
- 마스킹은 정해진 패턴만 찾습니다. 모든 민감정보를 잡아내지는 못하므로, **비밀번호나 키가 담긴 파일은 애초에 커밋하지 마세요**(`.gitignore`, `.env` 활용).
- 전송량을 제한하면 AI가 변경의 일부만 보므로, 큰 변경에서는 요약이 덜 정확할 수 있습니다.

---

## 7. 비용 / 요청 횟수 제한

| 항목 | 내용 |
|---|---|
| 1회 실행당 호출 수 | **최대 2회** (첫 요청 1회 + 형식 위반 시 재요청 1회). 호출을 시도하면 `[INFO] AI API 호출 횟수`로 표시 |
| 변경 없음 | AI를 호출하지 않고 종료 |
| 토큰 사용량 | 실행할 때마다 `입력 / 출력 / 추론` 토큰 수를 표시. 비용은 토큰 수에 비례 |
| 코디세이 | 2026-12-18 콘솔 기준 `gpt-5.4-mini`는 0.5배, `gpt-5.4`는 1배, `gpt-5.5`는 2배입니다. 모델 변경 전 콘솔 문서의 차감 배수와 잔여 토큰을 확인하세요. |
| OpenRouter 무료 모델 | 과금은 없지만 분당·일일 요청 수 제한이 있습니다(계정 상태에 따라 다름, [공식 문서](https://openrouter.ai/docs/api-reference/limits)). 초과하면 `HTTP 429` 안내가 나옵니다 |
| Gemini 무료 티어 한도 | 모델별로 요청 수 제한이 있습니다. 개발 중 `gemini-2.5-flash` 무료 티어에서 **요청 20회 한도**를 넘어 `HTTP 429`가 발생했습니다. 최신 한도는 [공식 문서](https://ai.google.dev/gemini-api/docs/rate-limits)를 확인하세요 |

**권장 사용법**
- 큰 변경은 `--safe-mode`로 전송량과 민감정보 노출 위험을 줄이세요.
- 변경을 작은 단위로 나눠 커밋하면 AI 입력도 작아지고 결과도 정확해집니다.
- `--thinking-budget`은 기본값 `0`(추론 끔)을 권장합니다. 추론을 켜면 추론 토큰도 `--max-tokens` 한도에 포함됩니다. 개발 중 입력이 약 3,000토큰일 때 추론이 1,962토큰을 써서 답변이 잘린 적이 있습니다.
- `HTTP 429`가 나면 안내된 시간만큼 기다린 뒤 다시 실행하세요.

---

## 8. 프로젝트 구조

```
codyssey-ai-gitgen/
├── main.py        CLI 진입점: 옵션 해석, 전체 흐름(수집 → 안전 처리 → AI → 검증 → 출력)
├── git_utils.py   git status / diff 수집, 저장소 루트 확인
├── safety.py      safe-mode: 마스킹, 전송량 제한
├── ai_client.py   AI REST API 호출(urllib): Codyssey / Gemini / OpenRouter, HTTP·네트워크 오류 처리
├── prompts.py     커밋/PR 프롬프트(역할·형식·금지·예시), 응답 JSON 스키마, 파싱
├── formatter.py   형식 검증, 후처리, 구분선 출력
├── demo.py        일회용 Git 저장소와 모의 HTTP 시연
├── test_gitgen.py 오프라인 회귀 테스트
└── 평가시연.md     평가 문항별 확인 방법
```

## 9. 주의사항

- 생성된 커밋 메시지와 PR 본문은 **초안**입니다. 형식은 프로그램이 검사하지만 **내용이 맞는지는 사람이 확인**해야 합니다. 특히 safe-mode로 diff가 잘렸을 때는 일부 변경이 빠지거나 부정확하게 요약될 수 있습니다.
- `git diff` 원문은 외부 서버로 전송됩니다. 회사 코드 등 외부 전송이 허용되지 않는 코드에는 사용하지 마세요.
- 새 파일(untracked)은 `git add` 하기 전에는 diff에 내용이 없어 파일 이름만 전달됩니다.
