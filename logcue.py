"""Summarize build logs and recover context from the same source bytes."""
import argparse
import hashlib
import json
import re
import sys
from collections import deque
from pathlib import Path

ERROR = re.compile(r"error|exception|traceback|fatal|failed|\berr\b|错误|异常|失败", re.I)


# A trailing diagnostic must never be hidden.
CLEAN_RUST = re.compile(
    r"\s*test result: ok\. \d+ passed; 0 failed; \d+ ignored; "
    r"\d+ measured; \d+ filtered out(?:; finished in \d+(?:\.\d+)?s)?\s*"
)


def scan(path, *, tail=10, limit=10, width=240, encoding="utf-8",
         line=None, radius=2, counts_only=False, skip_clean_rust=False):
    if min(tail, limit, radius) < 0 or width < 1 or (line is not None and line < 1):
        raise ValueError("Invalid size or line number")
    if encoding not in ("utf-8", "gb18030", "cp1252"):
        raise ValueError("Unsupported encoding")
    digest = hashlib.sha256()
    recent = deque(maxlen=tail)
    first, context = [], []
    count = hits = bad = skipped = 0
    with Path(path).open("rb") as source:
        for count, raw in enumerate(source, 1):
            digest.update(raw)
            try:
                text = raw.decode(encoding)
            except UnicodeDecodeError:
                bad += 1
                text = raw.decode(encoding, errors="replace")
            text = text.rstrip("\r\n")
            if count == 1:
                text = text.removeprefix("\ufeff")
            match = ERROR.search(text)
            if match and skip_clean_rust and CLEAN_RUST.fullmatch(text):
                skipped += 1
                match = None
            hits += int(bool(match))
            if counts_only:
                continue
            if line is not None and abs(count - line) > radius:
                continue
            start = max(0, match.start() - width // 3) if match else 0
            start = min(start, max(0, len(text) - width))
            item = dict(line=count, text=text[start:start + width],
                        start_column=start + 1, clipped=len(text) > width)
            if line is not None:
                context.append(item)
            else:
                recent.append(item)
                if match and len(first) < limit:
                    first.append(item)
    if line is not None and line > count:
        raise ValueError("Line outside source")
    result = dict(sha256=digest.hexdigest(), lines=count, keyword_lines=hits,
                  invalid_encoding_lines=bad, encoding=encoding)
    if skip_clean_rust:
        result["skipped_clean_rust"] = skipped
    if not counts_only:
        if line is None:
            result.update(first=first, tail=list(recent))
        else:
            result.update(context=context)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--encoding", default="utf-8")
    parser.add_argument("--tail", type=int, default=10)
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--width", type=int, default=240)
    parser.add_argument("--radius", type=int, default=2)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--line", type=int)
    mode.add_argument("--counts-only", action="store_true")
    parser.add_argument("--skip-clean-rust", action="store_true",
                        help="Exclude successful Rust test summaries from keyword hits")
    parser.add_argument("--expect-sha256")
    parser.add_argument("-o", "--output", type=Path)
    args = parser.parse_args()
    try:
        result = scan(args.source, tail=args.tail, limit=args.limit,
                      width=args.width, encoding=args.encoding, line=args.line,
                      radius=args.radius, counts_only=args.counts_only,
                      skip_clean_rust=args.skip_clean_rust)
        if args.expect_sha256 and result["sha256"] != args.expect_sha256.lower():
            parser.error("Source digest mismatch. Regenerate the summary.")
        data = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
        if args.output:
            with args.output.open("x", encoding="utf-8") as dest:
                dest.write(data)
        else:
            sys.stdout.buffer.write(data.encode("utf-8"))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
