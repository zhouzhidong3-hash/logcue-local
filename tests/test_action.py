import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class ActionTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.out = self.root / "outputs"
        self.summary = self.root / "summary"
        self.work = self.root / "workspace"
        self.work.mkdir()
        (self.work / "ci logs").mkdir()
        (self.work / "ci logs/private.log").write_bytes(
            b"error C100\nerror C200 private-value ::warning::\n")
        (self.work / "test.log").write_bytes(b"error C100\n")
        (self.work / "before.log").write_bytes(b"error C100\nerror C300\n")

    def invoke(self, **overrides):
        env = dict(os.environ)
        env.update(GITHUB_ACTION_PATH=str(Path(__file__).resolve().parents[1]),
                   GITHUB_WORKSPACE=str(self.work), GITHUB_OUTPUT=str(self.out),
                   GITHUB_STEP_SUMMARY=str(self.summary),
                   LOGCUE_LOGS="ci logs/private.log\r\ntest.log\n",
                   LOGCUE_BASELINE="", LOGCUE_ENCODING="utf-8", LOGCUE_LIMIT="1", LOGCUE_FAIL="false")
        env.update(overrides)
        command = ("import os,sys;sys.path.insert(0,os.environ['GITHUB_ACTION_PATH']);"
                   "from logcue_action import main;sys.exit(main())")
        return subprocess.run([sys.executable, "-I", "-S", "-c", command],
                              env=env, cwd=self.work, capture_output=True)

    def test_summary_and_hidden_rows(self):
        r = self.invoke(LOGCUE_BASELINE="before.log")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.out.read_text().splitlines(), ["keyword-lines=3", "groups=2", "new-groups=1"])
        report = self.summary.read_text()
        self.assertIn("1 current groups omitted", report)
        self.assertIn("File 1, line 2", report)
        self.assertIn("1 absent", report)
        for word in ("private", "::warning::", "C100", "test.log"):
            self.assertNotIn(word, report)
        self.assertFalse(r.stdout or r.stderr)

    def test_fail_after_writing(self):
        self.assertEqual(self.invoke(LOGCUE_FAIL="true", LOGCUE_BASELINE="before.log").returncode, 1)
        self.assertIn("1 new", self.summary.read_text())

    def test_no_baseline(self):
        self.assertEqual(self.invoke().returncode, 0)
        self.assertIn("new-groups=\n", self.out.read_text())
        self.assertIn("2 observed", self.summary.read_text())

    def test_increased_is_not_new(self):
        r = self.invoke(LOGCUE_BASELINE="ci logs/private.log", LOGCUE_FAIL="true")
        self.assertEqual(r.returncode, 0)
        self.assertIn("1 increased", self.summary.read_text())

    def test_invalid_input(self):
        for options in (dict(LOGCUE_LOGS=""), dict(LOGCUE_FAIL="true"), dict(LOGCUE_LIMIT="501"),
                        dict(LOGCUE_ENCODING="wrong"), dict(LOGCUE_LOGS="../outputs"),
                        dict(LOGCUE_LOGS="test.log\ntest.log"), dict(LOGCUE_LOGS="ci logs"),
                        dict(LOGCUE_LOGS="missing-private-path"), dict(LOGCUE_FAIL="maybe")):
            r = self.invoke(**options)
            self.assertEqual(r.returncode, 2)
            self.assertNotIn(b"private", r.stderr)
            self.assertFalse(self.out.exists() or self.summary.exists())

    def test_unreadable_bytes(self):
        (self.work / "test.log").write_bytes(b"private-value\xff")
        r = self.invoke()
        self.assertEqual(r.returncode, 2)
        self.assertNotIn(b"private", r.stderr)
        self.assertFalse(self.summary.exists())
