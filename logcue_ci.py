"""Compare keyword lines across builds without printing their contents."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys

if __package__:
    from .logcue import CLEAN_RUST, ERROR
else:
    from logcue import CLEAN_RUST, ERROR

ANSI = re.compile(r"\x1b\[[0-9;]*m")
UTC = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?Z\s+")
KINDS = (
    ("memory", re.compile(r"out of memory|memoryerror|内存不足", re.I)),
    ("timeout", re.compile(r"timed? ?out|超时", re.I)),
    ("compiler", re.compile(r"\berror(?:\s+[A-Z]+\d+|\[E\d+\])|编译错误", re.I)),
    ("tests", re.compile(r"\btest\b|assertion|测试失败", re.I)),
    ("exception", re.compile(r"traceback|exception|异常", re.I)),
)


def collect(paths, encoding, max_groups):
    counts, first, files = Counter(), {}, []
    for index, path in enumerate(paths, 1):
        digest = hashlib.sha256()
        hits = lines = skipped = 0
        try:
            with path.open("rb") as source:
                for lines, raw in enumerate(source, 1):
                    digest.update(raw)
                    text = raw.decode(encoding).strip()
                    if lines == 1:
                        text = text.removeprefix("\ufeff")
                    text = UTC.sub("", ANSI.sub("", text))
                    if not ERROR.search(text):
                        continue
                    if CLEAN_RUST.fullmatch(text):
                        skipped += 1
                        continue
                    hits += 1
                    key = hashlib.sha256(text.encode("utf8")).digest()
                    if key not in first:
                        if len(first) >= max_groups:
                            raise ValueError("Too many distinct matches. Raise --max-groups or split the job.")
                        kind = next((name for name, pattern in KINDS if pattern.search(text)), "other")
                        first[key] = dict(file=index, line=lines, category=kind)
                    counts[key] += 1
        except UnicodeError:
            raise ValueError(f"Encoding error at input {index}, line {lines}. Check --encoding.") from None
        except OSError:
            raise ValueError(f"Cannot read input {index}.") from None
        files.append(dict(file=index, sha256=digest.hexdigest(), lines=lines,
                          keyword_lines=hits, skipped_clean_rust=skipped))
    return counts, first, files


def compare(current, baseline=(), encoding="utf-8", limit=20, max_groups=50000):
    if not current or limit < 1 or max_groups < 1:
        raise ValueError("Provide current logs and positive limits.")
    try:
        before, _, old_files = collect(baseline, encoding, max_groups)
    except ValueError as exc:
        raise ValueError(f"Baseline: {exc}") from None
    after, first, files = collect(current, encoding, max_groups)
    totals = dict(new=0, increased=0, unchanged=0, decreased=0, absent=len(before.keys() - after.keys()))
    if not baseline:
        totals = {"observed": 0}
    rows = []
    for key, count in after.items():
        old = before[key]
        change = ("observed" if not baseline else "new" if not old else "increased" if count > old
                  else "decreased" if count < old else "unchanged")
        totals[change] += 1
        rows.append(dict(**first[key], change=change, previous=old, current=count))
    rows.sort(key=lambda r: (list(totals).index(r["change"]), -r["current"], r["file"], r["line"]))
    return dict(files=files, baseline=old_files, groups=totals, rows=rows[:limit],
                omitted=len(rows[limit:]), keyword_lines=sum(after.values()))


def markdown(report):
    groups = report["groups"]
    stats = ", ".join(f"{n} {k}" for k, n in groups.items())
    lines = ["## Logcue build comparison", "",
             f"{report['keyword_lines']} matching lines in {len(report['files'])} current logs.",
             f"Groups: {stats}.", "",
             "| Change | Category | Previous | Current | First occurrence |",
             "| --- | --- | ---: | ---: | --- |"]
    for r in report["rows"]:
        lines.append(f"| {r['change']} | {r['category']} | {r['previous']} | {r['current']} "
                     f"| File {r['file']}, line {r['line']} |")
    lines.extend(["", f"{report['omitted']} current groups omitted. File numbers follow argument order.",
                  "Keyword matches are hints. Keep the original build exit status."])
    return "\n".join(lines)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("logs", nargs="+", type=Path)
    p.add_argument("--baseline", type=Path, action="append", default=[], help="Repeat for each prior log")
    p.add_argument("--encoding", choices=["utf-8", "gb18030", "cp1252"], default="utf-8")
    p.add_argument("--limit", type=int, default=20)
    p.add_argument("--max-groups", type=int, default=50000)
    p.add_argument("--markdown", action="store_true")
    p.add_argument("--fail-on-new", action="store_true")
    p.add_argument("-o", "--output", type=Path)
    args = p.parse_args()
    if args.fail_on_new and not args.baseline:
        p.error("--fail-on-new requires at least one --baseline")
    try:
        result = compare(args.logs, args.baseline, args.encoding, args.limit, args.max_groups)
        data = markdown(result) if args.markdown else json.dumps(result, indent=2)
        if args.output:
            with args.output.open("x", encoding="utf8") as out:
                out.write(data + "\n")
        else:
            sys.stdout.buffer.write((data + "\n").encode("utf8"))
    except ValueError as exc:
        p.error(str(exc))
    except OSError:
        p.error("Cannot write the report. Choose a new writable destination.")
    return int(args.fail_on_new and result["groups"]["new"] > 0)


if __name__ == "__main__":
    raise SystemExit(main())
