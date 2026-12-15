import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from logcue_ci import compare, markdown


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.old = self.write("before", "error C123\nfailed x\nfatal\nfatal\n异常\n")
        self.a = self.write("private-name", "2026-01-02T13:45:32.000Z \x1b[31merror C123\x1b[0m\n"
                            "fatal\nfailed x\nerror C124\n")
        self.b = self.write("private-other", "failed x\nerror C124\n")

    def write(self, name, text):
        path = self.folder / name
        path.write_bytes(text.encode("utf8"))
        return path

    def cli(self, *args):
        return subprocess.run([sys.executable, "logcue_ci.py", *args], capture_output=True)

    def test_groups(self):
        result = compare([self.a, self.b], [self.old])
        self.assertEqual(result["groups"], dict(new=1, increased=1, decreased=1, unchanged=1, absent=1))
        self.assertEqual(result["rows"][0], dict(change="new", category="compiler",
                         previous=0, current=2, file=1, line=4))
        self.assertEqual(result["keyword_lines"], 6)

    def test_omissions(self):
        result = compare([self.a, self.b], [self.old], limit=1)
        self.assertEqual(result["omitted"], 3)
        self.assertEqual(result["groups"]["increased"], 1)
        with self.assertRaises(ValueError):
            compare([self.a], max_groups=1)

    def test_no_excerpts(self):
        raw = self.write("private-file", "error PATH_SECRET | ::warning:: private-value\n")
        result = compare([raw])
        for data in (json.dumps(result), markdown(result)):
            for word in ("private", "PATH_SECRET", "::warning::", str(self.folder)):
                self.assertNotIn(word, data)
        self.assertNotIn(result["files"][0]["sha256"], markdown(result))

    def test_exit_and_protection(self):
        self.assertEqual(self.cli(self.a, "--baseline", self.old, "--fail-on-new").returncode, 1)
        self.assertEqual(self.cli(self.a, "--baseline", self.a, "--fail-on-new").returncode, 0)
        self.assertEqual(self.cli(self.a, "--fail-on-new").returncode, 2)
        original = self.a.read_bytes()
        self.assertEqual(self.cli(self.a, "-o", self.a).returncode, 2)
        self.assertEqual(self.a.read_bytes(), original)

    def test_unreadable(self):
        for path in (self.folder / "private-missing", self.a):
            if path == self.a:
                path.write_bytes(b"private-secret\xff")
            proc = self.cli(path)
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(proc.stdout, b"")
            self.assertNotIn(b"private", proc.stderr)

    def test_chinese_and_rust(self):
        path = self.folder / "build"
        path.write_bytes(("测试失败\ntest result: ok. 1 passed; 0 failed; 0 ignored; "
                          "0 measured; 0 filtered out\n").encode("gb18030"))
        result = compare([path], encoding="gb18030")
        self.assertEqual(result["files"][0]["skipped_clean_rust"], 1)
        self.assertEqual(result["rows"][0]["category"], "tests")

    def test_without_history(self):
        result = compare([self.a, self.b])
        self.assertEqual(result["groups"], {"observed": 4})
        self.assertNotIn("new", markdown(result))
