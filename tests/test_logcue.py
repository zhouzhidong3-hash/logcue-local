import hashlib
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from logcue import scan


class LogTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "private.log"
        self.raw = "ready\r\n错误\nfailed\nend".encode()
        self.path.write_bytes(self.raw)

    def test_summary(self):
        result = scan(self.path, limit=1, tail=1)
        self.assertEqual(result["sha256"], hashlib.sha256(self.raw).hexdigest())
        self.assertEqual(result["keyword_lines"], 2)
        self.assertEqual(result["first"][0]["line"], 2)
        self.assertEqual(result["tail"][0]["line"], 4)

    def test_context(self):
        self.assertEqual([i["line"] for i in scan(self.path, line=1, radius=1)["context"]], [1, 2])
        with self.assertRaises(ValueError):
            scan(self.path, line=5)

    def test_counts(self):
        self.assertEqual(set(scan(self.path, counts_only=True)),
                         {"sha256", "encoding", "lines", "keyword_lines", "invalid_encoding_lines"})

    def test_decode(self):
        self.path.write_bytes("失败".encode("gb18030"))
        self.assertEqual(scan(self.path, encoding="gb18030")["keyword_lines"], 1)
        self.assertEqual(scan(self.path)["invalid_encoding_lines"], 1)

    def test_empty(self):
        self.path.write_bytes(b"")
        self.assertEqual(scan(self.path)["lines"], 0)

    def test_late_match(self):
        self.path.write_bytes(b"x" * 50000 + b"fatal")
        self.assertIn("fatal", scan(self.path, width=16)["first"][0]["text"])

    def test_cli(self):
        cmd = [sys.executable, "logcue.py", str(self.path)]
        for options in (["--expect-sha256", "0"*64], ["-o", str(self.path)], ["--tail", "-1"]):
            proc = subprocess.run(cmd + options, capture_output=True)
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(proc.stdout, b"")
        self.assertEqual(self.path.read_bytes(), self.raw)

    def test_clean_rust_is_opt_in(self):
        clean = "test result: ok. 7 passed; 0 failed; 1 ignored; 0 measured; 4 filtered out; finished in 0.01s"
        lines = [clean, clean.replace("0 failed", "10 failed"),
                 clean + " fatal: write failed", clean.replace("ok.", "FAILED.")]
        self.path.write_bytes(("\r\n".join(lines)).encode())
        original = scan(self.path)
        filtered = scan(self.path, skip_clean_rust=True)
        self.assertEqual(original["keyword_lines"], 4)
        self.assertEqual(filtered["skipped_clean_rust"], 1)
        self.assertEqual([x["line"] for x in filtered["first"]], [2, 3, 4])
        self.assertEqual(original["tail"], filtered["tail"])
        self.assertEqual(original["sha256"], filtered["sha256"])
        self.assertEqual(scan(self.path, skip_clean_rust=True, line=1)["context"][0]["text"], clean)

    def test_rust_cli_counts(self):
        import json
        self.path.write_bytes(b"test result: ok. 3 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out\n")
        data = json.loads(subprocess.check_output(
            [sys.executable, "logcue.py", str(self.path), "--skip-clean-rust", "--counts-only"]))
        self.assertEqual(data["keyword_lines"], 0)
        self.assertEqual(data["skipped_clean_rust"], 1)
        self.assertNotIn("tail", data)
