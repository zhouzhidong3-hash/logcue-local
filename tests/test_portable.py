import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

from build_portable import build


class PortableTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.archive = self.root / "portable app.pyz"
        self.digest = build(self.archive)

    def invoke(self, *args, expected=0):
        result = subprocess.run([sys.executable, "-I", "-S", self.archive, *args],
                                cwd=self.root, capture_output=True)
        self.assertEqual(result.returncode, expected, result.stderr)
        return result.stdout.decode("utf-8")

    def test_reproducible_source(self):
        self.assertEqual(self.digest, build(self.root / "second.pyz"))
        with self.assertRaises(FileExistsError):
            build(self.archive)
        with ZipFile(self.archive) as archive:
            self.assertEqual(archive.namelist(),
                             ["__main__.py", "logcue.py", "logcue_ci.py", "LICENSE"])
            for item in archive.namelist():
                name = "portable.py" if item == "__main__.py" else item
                data = (Path(__file__).resolve().parents[1] / name).read_bytes()
                self.assertEqual(archive.read(item), data.replace(b"\r\n", b"\n"))

    def test_demo(self):
        self.assertIn("1 new", self.invoke("demo"))
        self.assertIn("| new | compiler | 0 | 2 | File 1, line 2 |", self.invoke("demo"))
        self.assertIn("Usage:", self.invoke("--help"))
        self.invoke("demo", "unexpected", expected=2)
        self.assertEqual(list(self.root.iterdir()), [self.archive])

    def test_compare_and_verified_scan(self):
        current = self.root / "current job.log"
        current.write_bytes(b"start\nerror C101 private-line\n")
        old = self.root / "baseline.log"
        old.write_bytes(b"start\n")
        args = ("compare", current, "--baseline", old, "--fail-on-new")
        report = json.loads(self.invoke(*args, expected=1))
        self.assertEqual(report["groups"]["new"], 1)
        md = self.invoke(*args, "--markdown", expected=1)
        self.assertNotIn("private-line", md)
        self.assertNotIn(current.name, md)
        self.assertNotIn("private-line", self.invoke("scan", current, "--counts-only"))
        scan = ("scan", current, "--expect-sha256", report["files"][0]["sha256"],
                "--line", "2", "--radius", "0")
        self.assertIn("private-line", self.invoke(*scan))
        current.write_bytes(b"new\nerror C102\n")
        self.assertEqual(self.invoke(*scan, expected=2), "")
