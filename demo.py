"""외부 통신 없이 실제 Git 수집부터 결과 출력까지 재현하는 평가용 예제."""

import io
import json
import os
import socket
import subprocess
import sys
import tempfile
from contextlib import contextmanager, redirect_stderr
from pathlib import Path
from unittest.mock import patch

import ai_client
import main

ROOT = Path(__file__).resolve().parent
ORIGINAL = "def average(values):\n    return sum(values) / len(values)\n"
FIXED = ORIGINAL.replace("    return sum", "    if not values:\n        return 0\n    return sum")
COMMIT = {
    "title": "fix: 빈 목록의 평균 계산 시 0 반환",
    "body": ["calc.py의 average에서 빈 목록을 먼저 검사해 0으로 나누는 오류 방지"],
}
PR = {
    "title": COMMIT["title"],
    "why": ["빈 목록의 길이는 0이므로 평균을 구할 때 나눗셈 오류가 발생한다."],
    "what": ["calc.py의 average에서 입력이 비어 있으면 0을 반환한다."],
    "how_to_test": ['python3 -c "from calc import average; assert average([]) == 0 and average([2,4]) == 3"'],
}


def git(*args):
    subprocess.run(["git", *args], check=True, capture_output=True)


@contextmanager
def sample_repo():
    """상위 저장소, 실제 키, 사용자 Git 설정과 분리된 일회용 저장소."""
    previous = Path.cwd()
    env = {
        "PATH": os.environ["PATH"],
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_AUTHOR_NAME": "Demo",
        "GIT_AUTHOR_EMAIL": "demo@example.test",
        "GIT_COMMITTER_NAME": "Demo",
        "GIT_COMMITTER_EMAIL": "demo@example.test",
        "GEMINI_API_KEY": "offline-placeholder",
    }
    with tempfile.TemporaryDirectory(dir=ROOT, prefix=".gitgen-demo-") as directory, \
            patch.dict(os.environ, env, clear=True), \
            patch.object(ai_client, "ENV_FILE", Path(directory) / ".env"), \
            patch.object(socket.socket, "connect", side_effect=AssertionError("외부 통신 금지")), \
            patch("urllib.request.urlopen") as transport:
        try:
            os.chdir(directory)
            git("init", "-q", "-b", "main", "--template=")
            Path("calc.py").write_text(ORIGINAL, encoding="utf-8")
            git("add", "calc.py")
            git("commit", "-qm", "기준 코드")
            yield transport
        finally:
            os.chdir(previous)


def gemini(draft, reason="STOP"):
    """실제 HTTP 응답의 read()를 흉내 낸다. 토큰 사용량은 측정하지 않는다."""
    text = draft if isinstance(draft, str) else json.dumps(draft, ensure_ascii=False)
    candidate = {"content": {"parts": [{"text": text}]}, "finishReason": reason}
    return io.BytesIO(json.dumps({"candidates": [candidate]}).encode())


def mock_response(request, timeout):
    body = json.loads(request.data)
    config = body["generationConfig"]
    prompt = body["contents"][0]["parts"][0]["text"]
    if "+    if not values:" not in prompt:
        raise AssertionError("예제 변경이 프롬프트에 포함되지 않았습니다.")
    print(f"[모의 HTTP] POST 차단 · maxOutputTokens={config['maxOutputTokens']}")
    if "why" in config["responseSchema"]["properties"]:
        return gemini(PR)
    # 실제 모델의 토큰 계산이 아니다. 예제에서는 상한에 따라 두 준비 문구 중 하나를 선택한다.
    if config["maxOutputTokens"] <= 64:
        return gemini({**COMMIT, "body": []})
    return gemini(COMMIT)


def demo():
    print("로컬 시연 | 실제 Git + 모의 API 응답 | 외부 요청 0회 | 토큰 수는 미측정(0)")
    with sample_repo() as transport:
        transport.side_effect = mock_response

        def run(*args, expected=0, calls=1):
            print("\n[모의 시연] python3 main.py", *args)
            transport.reset_mock()
            code = main.main(list(args))
            if code != expected or transport.call_count != calls:
                raise AssertionError(f"종료 코드 {code}, 모의 요청 {transport.call_count}회")
            print(f"[확인] 종료 코드 {code} · 모의 요청 {transport.call_count}회")

        run("commit", calls=0)
        git("switch", "-qc", "fix/empty-average")
        Path("calc.py").write_text(FIXED, encoding="utf-8")
        git("add", "calc.py")
        # 예제 작성자가 정한 검사만 수행한다. AI 응답의 명령은 실행하지 않는다.
        subprocess.run([sys.executable, "-B", "-c",
                        "from calc import average; assert average([]) == 0 and average([2,4]) == 3"],
                       check=True)
        print("[예제 확인] 빈 목록은 0, [2, 4]는 3을 반환합니다.")
        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}):
            run("commit", expected=1, calls=0)
        print("\n[비교] 64와 256의 본문 차이는 미리 정한 예시입니다. 실제 모델의 효과는 미측정입니다.")
        run("commit", "--safe-mode", "--max-tokens", "64")
        run("commit", "--safe-mode", "--max-tokens", "256")
        git("commit", "-qm", COMMIT["title"])
        run("pr", "--base", "main", "--safe-mode", "--context", "빈 목록에서 나눗셈 오류 발생")
    print("\n[완료] 임시 저장소 정리 완료 · 실제 API 사용 없음")


if __name__ == "__main__":
    with redirect_stderr(sys.stdout):
        demo()
