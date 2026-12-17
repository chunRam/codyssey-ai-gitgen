"""python3 -B -m unittest -v 로 실행. HTTP 전송은 모두 차단한다."""

import io
import json
import os
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from urllib.error import HTTPError, URLError

import formatter
import git_utils
import main
import prompts
import safety
from demo import COMMIT, FIXED, PR, gemini, git, sample_repo


class LocalCLI(unittest.TestCase):
    def setUp(self):
        repo = sample_repo()
        self.http = repo.__enter__()
        self.addCleanup(repo.__exit__, None, None, None)
        self.calc = Path("calc.py")
        self.calc.write_text(FIXED, encoding="utf-8")

    def cli(self, *args, code=0, calls=1, replies=()):
        self.http.reset_mock()
        self.http.side_effect = replies
        log = io.StringIO()
        with redirect_stdout(log), redirect_stderr(log):
            try:
                actual = main.main(list(args))
            except SystemExit as error:
                actual = error.code
        output = log.getvalue()
        self.assertEqual(actual, code, output)
        self.assertEqual(self.http.call_count, calls, output)
        self.assertEqual("[DONE]" in output, code == 0 and calls > 0, output)
        return output

    def prompt(self):
        return json.loads(self.http.call_args.args[0].data)["contents"][0]["parts"][0]["text"]

    def test_clean_and_missing_key(self):
        del os.environ["GEMINI_API_KEY"]
        for cmd in ("commit", "pr"):
            self.assertIn("API Key 환경변수", self.cli(cmd, code=1, calls=0))
        git("restore", "calc.py")
        for cmd in ("commit", "pr"):
            self.assertIn("변경 사항이 없습니다", self.cli(cmd, calls=0))

    def test_no_initial_commit(self):
        Path("empty").mkdir()
        os.chdir("empty")
        git("init", "-q", "-b", "main", "--template=")
        self.assertIn("변경 사항이 없습니다", self.cli("pr", calls=0))

    def test_bad_base_and_subdirectory(self):
        self.assertIn("기준 브랜치", self.cli("pr", "--base", "missing", code=1, calls=0))
        Path("sub").mkdir()
        os.chdir("sub")
        self.assertIn("루트", self.cli("commit", code=1, calls=0))

    def test_bad_options(self):
        for option, value in [("--temperature", "nan"), ("--temperature", "2.1"),
                              ("--max-tokens", "0"), ("--thinking-budget", "-2")]:
            self.cli("commit", option, value, code=2, calls=0)

    def test_staged_and_request(self):
        git("add", "calc.py")
        self.calc.write_text("not_staged = True", encoding="utf-8")
        Path("다른 파일.py").touch()
        log = self.cli("commit", "--temperature", "0.1", "--max-tokens", "256",
                       "--model", "gemini-2.5-example", replies=[gemini(COMMIT)])
        self.assertIn("--- Commit Message ---\n" + COMMIT["title"], log)
        self.assertIn("- " + COMMIT["body"][0], log)
        self.assertIn("staged", log)
        req = self.http.call_args.args[0]
        self.assertEqual(req.get_method(), "POST")
        self.assertIn("gemini-2.5-example", req.full_url)
        self.assertNotIn("offline-placeholder", req.full_url + log)
        self.assertEqual(req.get_header("X-goog-api-key"), "offline-placeholder")
        config = json.loads(req.data)["generationConfig"]
        self.assertEqual(config["temperature"], 0.1)
        self.assertEqual(config["maxOutputTokens"], 256)
        self.assertEqual(config["responseSchema"], prompts.COMMIT_SCHEMA)
        self.assertIn("+    if not values:", self.prompt())
        self.assertNotIn("not_staged", self.prompt())
        self.assertNotIn("다른 파일", self.prompt())

    def test_working_tree_and_untracked(self):
        Path("메모.txt").write_text("untracked contents", encoding="utf-8")
        changes = git_utils.collect_commit_changes()
        self.assertIn("메모.txt", [c.path for c in changes.files])
        self.assertNotIn("untracked contents", changes.diff)
        self.assertIn("+    if not values:", changes.diff)
        self.assertEqual(changes.diff_source, "working tree")
        self.cli("pr", replies=[gemini(PR)])
        self.assertIn("+    if not values:", self.prompt())

    def test_pr_range_and_headers(self):
        git("switch", "-qc", "fix/avg")
        git("commit", "-qam", "수정")
        self.calc.write_text("later = True", encoding="utf-8")
        log = self.cli("pr", "--context", "평균 오류", replies=[gemini(PR)])
        self.assertIn("main...HEAD", self.prompt())
        self.assertIn("평균 오류", self.prompt())
        self.assertNotIn("later", self.prompt())
        self.assertIn("--- PR Title ---\n" + PR["title"], log)
        for header in ("Why", "What", "How to Test"):
            self.assertIn(f"## {header}\n- ", log)

    def test_retry_success(self):
        log = self.cli("pr", calls=2, replies=[gemini({**PR, "why": [None, "- "]}), gemini(PR)])
        self.assertIn("규칙 위반", self.prompt())
        self.assertIn("## Why", self.prompt())
        self.assertIn("형식 검증 통과", log)

    def test_incomplete_answers_fail(self):
        for cmd, draft in [("pr", {**PR, "what": []}), ("pr", {**PR, "title": None}),
                           ("commit", {"title": ""}), ("commit", {"title": "누락"})]:
            log = self.cli(cmd, code=1, calls=2, replies=[gemini(draft), gemini(draft)])
            self.assertIn("초안 생성 실패", log)
        self.cli("commit", code=1, calls=2, replies=[gemini({"title": "fix: " + "가"*80}),
                                                     gemini("invalid")])

    def test_fix_long_title_and_bullets(self):
        for cmd, draft, limit in [("commit", {"body": ["a", "b", "c"]}, 72), ("pr", PR, 80)]:
            long = {**draft, "title": "fix: " + "가"*90}
            log = self.cli(cmd, calls=2, replies=[gemini(long), gemini(long)])
            title = next(line for line in log.splitlines() if line.startswith("fix: "))
            self.assertEqual(len(title), limit)
            self.assertIn("[FIX]", log)
            self.assertNotIn("\n- c\n", log)

    def test_transport_errors(self):
        payload = io.BytesIO(b'{"error":{"message":"offline-placeholder"}}')
        for response, label in [
            (HTTPError("offline", 401, "", {}, payload), "HTTP 401"),
            (HTTPError("offline", 429, "", {}, io.BytesIO()), "HTTP 429"),
            (HTTPError("offline", 503, "", {}, io.BytesIO()), "HTTP 503"),
            (URLError("disconnected"), "네트워크"), (URLError(TimeoutError()), "초과"),
            (ConnectionResetError(), "중단"), (io.BytesIO(b"[]"), "구조"),
            (io.BytesIO(b"not-json"), "JSON"), (io.BytesIO(b"\xff"), "JSON"),
            (gemini("{", "MAX_TOKENS"), "--max-tokens"),
        ]:
            with self.subTest(label=label):
                log = self.cli("commit", code=1, replies=[response])
                self.assertIn(label, log)
                self.assertNotIn("offline-placeholder", log)

    def test_codyssey_dotenv_and_auto_selection(self):
        key = "sk-cody-live-" + "a" * 32
        Path(".env").write_text(f'LLM_API_KEY=ignored\nCODYSSEY_API_KEY="{key}" # local\n')
        for cmd, draft in [("commit", COMMIT), ("pr", PR)]:
            choice = {"message": {"content": json.dumps(draft)}, "finish_reason": "stop"}
            response = io.BytesIO(json.dumps({"choices": [choice]}).encode())
            log = self.cli(cmd, "--safe-mode", "--context", key,
                           "--max-tokens", "384", replies=[response])
            req = self.http.call_args.args[0]
            self.assertEqual(req.full_url, "https://copa.codyssey.kr/v1/chat/completions")
            self.assertEqual(req.get_header("Authorization"), "Bearer " + key)
            self.assertNotIn(key, log + req.data.decode())
            self.assertIn("[MASKED:", req.data.decode())
            body = json.loads(req.data)
            self.assertEqual(body["model"], "gpt-5.4-mini")
            self.assertEqual(body["max_completion_tokens"], 384)
            self.assertNotIn("response_format", body)
            self.assertIn("JSON", body["messages"][0]["content"])
            self.assertNotIn("reasoning", body)
            self.assertIn("provider=codyssey", log)
        self.cli("commit", "--provider", "gemini", replies=[gemini(COMMIT)])
        self.assertIn("generativelanguage.googleapis.com", self.http.call_args.args[0].full_url)

    def test_codyssey_credentials_and_errors(self):
        Path(".env").write_text("LLM_API_KEY=sk-or-v1-example\n")
        self.cli("commit", "--provider", "codyssey", code=1, calls=0)
        Path(".env").write_text("CODYSSEY_API_KEY=sk-or-v1-example\n")
        self.cli("commit", code=1, calls=0)
        os.environ["CODYSSEY_API_KEY"] = "sk-cody-live-test"
        for code in (401, 403, 429):
            err = HTTPError("offline", code, "", {}, io.BytesIO())
            log = self.cli("commit", code=1, replies=[err])
            self.assertIn(f"HTTP {code}", log)
            self.assertNotIn("sk-cody-live-test", log)
            req = self.http.call_args.args[0]
            self.assertEqual(req.get_header("Authorization"), "Bearer sk-cody-live-test")

    def test_codyssey_unsupported_feature(self):
        os.environ["CODYSSEY_API_KEY"] = "sk-cody-live-test"
        payload = io.BytesIO(b'{"error":{"message":"Requested feature is not supported."}}')
        err = HTTPError("offline", 400, "", {}, payload)
        log = self.cli("commit", code=1, calls=1, replies=[err])
        self.assertIn("지원하지 않는 요청 옵션", log)
        self.assertNotIn("Requested feature", log)

    def test_openrouter(self):
        os.environ["OPENROUTER_API_KEY"] = "placeholder"
        self.cli("commit", "--provider", "openrouter", "--model", "paid", calls=0, code=1)
        choice = {"message": {"content": json.dumps(COMMIT)}, "finish_reason": "stop"}
        response = io.BytesIO(json.dumps({"choices": [choice]}).encode())
        self.cli("commit", "--provider", "openrouter", "--model", "demo:free",
                 "--max-tokens", "128", "--temperature", "0.7", replies=[response])
        req = self.http.call_args.args[0]
        self.assertEqual(req.get_header("Authorization"), "Bearer placeholder")
        body = json.loads(req.data)
        self.assertEqual((body["temperature"], body["max_tokens"]), (0.7, 128))
        self.assertEqual(body["response_format"]["json_schema"]["schema"]["type"], "object")

    def test_safe_mode_on_off_including_retry(self):
        address = "demo@example.test"
        git("switch", "-qc", address)
        Path(address).write_text(address, encoding="utf-8")
        git("add", address)
        raw = self.cli("commit", "--context", address, replies=[gemini(COMMIT)])
        self.assertIn("[WARN]", raw)
        self.assertIn(address, self.prompt())
        log = self.cli("commit", "--safe-mode", "--context", address, calls=2,
                       replies=[gemini({"title": address}), gemini(COMMIT)])
        self.assertIn("[MASKED:EMAIL]", self.prompt())
        self.assertNotIn(address, log + self.prompt())


class Rules(unittest.TestCase):
    def test_title_boundaries_and_multiline(self):
        for n in (50, 51, 72, 73, 80, 81):
            title = "fix: " + "가" * (n - 5)
            commit = formatter.validate_commit(prompts.CommitDraft(title, []))
            self.assertEqual(commit.ok, n <= 72)
            self.assertEqual(bool(commit.warnings), 50 < n <= 72)
            self.assertEqual(formatter.validate_pr(prompts.PRDraft(title, ["a"], ["b"], ["c"])).ok, n <= 80)
        draft = prompts.parse_commit(json.dumps({"title": "fix: 한\n줄", "body": [None, "* 변경"]}))
        self.assertEqual(draft, prompts.CommitDraft("fix: 한 줄", ["변경"]))

    def test_safe_limits_and_patterns(self):
        diff = "".join(f"diff --git a/{i} b/{i}\n" + "+line\n"*20 for i in range(11))
        changes = git_utils.GitChanges("main", diff=diff)
        safe, report = safety.apply_safe_mode(changes)
        self.assertEqual((safe.diff_line_count, report.omitted_lines, report.omitted_files), (200, 31, 1))
        self.assertNotIn("a/10", safe.diff)
        self.assertEqual(changes.diff_line_count, 231)
        for prefix, n in [("sk-", 24), ("ghp_", 36), ("AIza", 35), ("AKIA", 16), ("xoxb-", 15)]:
            self.assertEqual(safety.count_secrets(prefix + "A" * n), 1)
