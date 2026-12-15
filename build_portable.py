"""Build a deterministic, uncompressed source-only Python application."""
import argparse
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile, ZipInfo


def build(destination):
    source = Path(__file__).resolve().parent
    with ZipFile(destination, "x") as archive:
        for name in ("portable.py", "logcue.py", "logcue_ci.py", "LICENSE"):
            member = ZipInfo("__main__.py" if name == "portable.py" else name)
            member.create_system = 3
            member.external_attr = 0o100644 << 16
            data = (source / name).read_bytes().replace(b"\r\n", b"\n")
            archive.writestr(member, data)
    return sha256(destination.read_bytes()).hexdigest()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", nargs="?", type=Path, default=Path("logcue.pyz"))
    args = parser.parse_args()
    try:
        print(build(args.destination), args.destination)
    except FileExistsError:
        parser.error("Destination exists. Choose a new path.")
