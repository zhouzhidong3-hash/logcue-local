"""Entry point for the portable Logcue source archive."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import logcue
import logcue_ci


def demo():
    """Compare two synthetic jobs against their common baseline."""
    with TemporaryDirectory() as folder:
        root = Path(folder)
        old, linux, windows = [root / name for name in ("old", "linux", "windows")]
        old.write_bytes(b"error C100\n")
        linux.write_bytes(b"error C100\n2026-01-01T00:00:01Z error C101\n")
        windows.write_bytes(b"\x1b[31merror C101\x1b[0m\r\n")
        report = logcue_ci.compare([linux, windows], [old])
        print(logcue_ci.markdown(report))
        print("\nSynthetic example: C100 was already present. Both jobs added C101.")
        print("Try your logs: python logcue.pyz compare current.log --baseline old.log --markdown")


def main():
    usage = ("Usage: python logcue.pyz demo\n"
             "       python logcue.pyz compare LOG [LOG ...] [--baseline OLD] [--markdown]\n"
             "       python logcue.pyz scan LOG [--counts-only]\n"
             "Use compare --help or scan --help for all options. "
             "Scan includes raw excerpts by default.")
    if len(sys.argv) == 1 or sys.argv[1] in ("-h", "--help"):
        print(usage)
        return 0
    command = sys.argv.pop(1)
    if command == "demo" and len(sys.argv) == 1:
        return demo()
    if command == "compare":
        return logcue_ci.main()
    if command == "scan":
        return logcue.main()
    print(usage, file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
