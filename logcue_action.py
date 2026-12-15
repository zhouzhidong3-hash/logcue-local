"""Runner adapter. Keep report data out of workflow command syntax."""
import os
from pathlib import Path
import sys

from logcue_ci import compare, markdown


def inputs(workspace, raw):
    paths = []
    seen = set()
    for line in raw.splitlines():
        if not line.strip():
            continue
        relative = Path(line.strip())
        if relative.anchor or ".." in relative.parts:
            raise ValueError
        resolved = (workspace / relative).resolve(strict=True)
        if not resolved.is_relative_to(workspace) or not resolved.is_file() or resolved in seen:
            raise ValueError
        paths.append(resolved)
        seen.add(resolved)
    return paths


def main():
    try:
        workspace = Path(os.environ["GITHUB_WORKSPACE"]).resolve(strict=True)
        logs = inputs(workspace, os.environ["LOGCUE_LOGS"])
        baseline = inputs(workspace, os.environ.get("LOGCUE_BASELINE", ""))
        encoding = os.environ.get("LOGCUE_ENCODING", "utf-8")
        limit = int(os.environ.get("LOGCUE_LIMIT", "20"))
        fail = os.environ.get("LOGCUE_FAIL", "false").lower()
        if not logs or not 1 <= limit <= 500 or encoding not in {"utf-8", "gb18030", "cp1252"}:
            raise ValueError
        if fail not in {"true", "false"} or (fail == "true" and not baseline):
            raise ValueError
        report = compare(logs, baseline, encoding, limit)
        new = report["groups"].get("new")
        groups = len(report["rows"]) + report["omitted"]
        with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf8") as f:
            f.write(markdown(report) + "\n")
        with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf8") as f:
            f.write(f"keyword-lines={report['keyword_lines']}\ngroups={groups}\n")
            f.write(f"new-groups={new if new is not None else ''}\n")
        return int(fail == "true" and bool(new))
    except (KeyError, OSError, RuntimeError, ValueError):
        print("Logcue could not summarize the inputs. Check log paths, encoding, limits and runner files.",
              file=sys.stderr)
        return 2
