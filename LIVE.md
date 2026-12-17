# API 실호출 검증

## 코디세이 연결 확인

2026-12-18에 B3-2의 공급자 자동 선택(`auto`)으로 `codyssey`와 `gpt-5.4-mini`가 선택됐습니다. Git 변경 내용을 보내지 않고 `1+1=?`을 한 번 요청해 `2`를 받았습니다. 입력은 21토큰, 출력은 4토큰이었고 종료 사유는 `stop`이었습니다.

커밋과 PR 요청에 `response_format`을 넣으면 코디세이가 HTTP 400(`unsupported_feature`)을 반환했습니다. 이 옵션을 빼고 프롬프트로 JSON을 요청한 뒤, 아래 `calc.py` 예제를 임시 저장소에서 실제로 실행했습니다. 두 명령 모두 `gpt-5.4-mini`의 첫 응답이 로컬 형식 검증을 통과했습니다.

| 명령 | 입력 토큰 | 출력 토큰 | 생성된 제목 |
|---|---:|---:|---|
| `commit --safe-mode` | 554 | 65 | fix: 빈 입력의 average() 반환값 처리 |
| `pr --base main --safe-mode` | 575 | 147 | fix: 빈 리스트 평균 계산 시 0 반환 |

## Gemini 커밋 메시지와 PR 초안 생성

2026-12-18에 새로 만든 예제 저장소에서 `gemini-2.5-flash`를 세 번 호출했습니다. 실제 프로젝트 파일과 키는 예제에 포함하지 않았습니다. 변경된 `calc.py`는 다음과 같습니다.

```diff
 def average(values):
+    if not values:
+        return 0
     return sum(values) / len(values)
```

`average([]) == 0`과 `average([2, 4]) == 3`을 Python에서 확인했습니다. 스테이징 상태에서 커밋 메시지를 요청하고 예제 브랜치에 그 변경을 커밋한 뒤 PR 초안을 두 번 요청했습니다. 세 번 모두 첫 응답이 형식 검증을 통과했습니다. 아래는 실행별 설정과 터미널 출력입니다.

### 평가 6번에서 비교할 내용

PR 두 건 모두 입력 599토큰, 생성 상한 1,024토큰, 추론 예산 0입니다. 온도 0.3에서는 127토큰으로 `len(values)`가 0이라는 이유를 설명했고, 1.2에서는 95토큰으로 오류 조건을 짧게 표현했습니다. 이 차이는 이번 관측 결과입니다. 온도를 올리면 항상 짧아진다는 뜻은 아닙니다.

### 커밋

```text
[INFO] 설정: provider=gemini, model=(공급자 기본값), temperature=0.1, max_tokens=512, thinking_budget=0, safe_mode=True
[INFO] Git status 수집 완료: 1개 파일 변경 감지
          M calc.py
[INFO] Git diff 수집 완료: 9줄 (staged)
[SAFE] 마스킹 대상 없음
[SAFE] AI 전송 예정 diff: 9줄
[INFO] AI API 요청 중... (provider=gemini, model=gemini-2.5-flash)
[INFO] 토큰 사용량: 입력 572 / 출력 45 / 추론 0 (finishReason=STOP)
[CHECK] 형식 검증 통과
[INFO] AI API 호출 횟수: 1회 (최대 2회)
[DONE] 커밋 메시지 생성 완료

--- Commit Message ---
fix: 빈 리스트 입력 시 평균 계산 오류 수정

- calc.py 의 average() 에 values 가 비어있을 경우 0을 반환하도록 예외 처리 추가
----------------------------------------
```

### PR 온도 0.3

```text
[INFO] 설정: provider=gemini, model=(공급자 기본값), temperature=0.3, max_tokens=1024, thinking_budget=0, safe_mode=True
[INFO] 현재 브랜치: fix/empty-average (기준: main)
[INFO] Git status 수집 완료: 1개 파일 변경 감지
          M calc.py
[INFO] Git diff 수집 완료: 9줄 (main...HEAD)
[SAFE] 마스킹 대상 없음
[SAFE] AI 전송 예정 diff: 9줄
[INFO] AI API 요청 중... (provider=gemini, model=gemini-2.5-flash)
[INFO] 토큰 사용량: 입력 599 / 출력 127 / 추론 0 (finishReason=STOP)
[CHECK] 형식 검증 통과
[INFO] AI API 호출 횟수: 1회 (최대 2회)
[DONE] PR 초안 생성 완료

--- PR Title ---
fix: 빈 리스트 입력 시 평균 계산 오류 수정
----------------------------------------

--- PR Body ---
## Why
- values가 빈 리스트일 때 len(values)로 인해 ZeroDivisionError가 발생하는 문제를 방지해야 한다

## What
- calc.py의 average 함수에 values가 비어있는지 확인하는 조건문 추가

## How to Test
- 파이썬 REPL 또는 테스트 코드에서 average([])를 호출하여 0이 반환되는지 확인
----------------------------------------
```

### PR 온도 1.2

```text
[INFO] 설정: provider=gemini, model=(공급자 기본값), temperature=1.2, max_tokens=1024, thinking_budget=0, safe_mode=True
[INFO] 현재 브랜치: fix/empty-average (기준: main)
[INFO] Git status 수집 완료: 1개 파일 변경 감지
          M calc.py
[INFO] Git diff 수집 완료: 9줄 (main...HEAD)
[SAFE] 마스킹 대상 없음
[SAFE] AI 전송 예정 diff: 9줄
[INFO] AI API 요청 중... (provider=gemini, model=gemini-2.5-flash)
[INFO] 토큰 사용량: 입력 599 / 출력 95 / 추론 0 (finishReason=STOP)
[CHECK] 형식 검증 통과
[INFO] AI API 호출 횟수: 1회 (최대 2회)
[DONE] PR 초안 생성 완료

--- PR Title ---
fix: 빈 리스트 입력 시 평균 계산 오류 수정
----------------------------------------

--- PR Body ---
## Why
- 빈 리스트가 입력될 때 ZeroDivisionError가 발생하는 문제를 해결해야 했다

## What
- calc.py 의 average 함수에 빈 리스트 체크 로직을 추가하여 0을 반환하도록 수정

## How to Test
- 파이썬 인터프리터에서 average([])를 호출하여 0이 반환되는지 확인
----------------------------------------
```
