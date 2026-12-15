# Logcue

[Report a problem](https://github.com/zhouzhidong3-hash/logcue-local/issues/new?template=report.yml) · English or 中文. Do not paste production logs, secrets, URLs, tokens, local paths or private build reports.

Find a failure in a long build log, then show the surrounding lines only if the file still matches the original SHA-256. Runs locally with Python 3.10+ and the standard library.

[中文说明](README.zh-CN.md) · [Test runs](../../actions/workflows/tests.yml)

## GitHub Actions

Save log files during the build, then put this step in the same job. The runner needs Python 3.10+ on PATH as python. No pip install, API token, cloud service or artifact upload is required. For reproducible builds pin a reviewed full commit SHA instead of a version tag.

~~~yaml
- name: Summarize failed build
  if: failure()
  id: summary
  uses: zhouzhidong3-hash/logcue-local@v0.5.0
  with:
    logs: |
      build/compile.log
      build/test.log
    limit: '10'
~~~

Paths are literal, relative to the workspace, one per line. Provide only files that exist. The action reads local files and appends a Markdown table to the job summary. It does not fetch previous builds. Filenames, raw lines and hashes are omitted from the table. Workflow configuration and runner diagnostics can still reveal input paths. Use trusted paths and retain the build's own failure status.

For comparison on successful builds too, remove the condition and add a baseline input listing previous files. Set fail-on-new to 'true' to fail on new groups only. An increase in an existing group does not trigger this gate. Invalid files, encodings or limits fail the step. Limit is 1–500, default 20. Use encoding utf-8, gb18030 or cp1252. The outputs keyword-lines and groups include rows hidden by the limit. The new-groups output is empty when no baseline was provided.

## Install the commands

Use a fresh Python 3.10+ virtual environment. Once installed, the commands work outside the repository. From an extracted release, use python -m pip install . instead. Script examples below assume the source directory.

    python -m pip install "https://github.com/zhouzhidong3-hash/logcue-local/archive/refs/tags/v0.5.0.zip"
    logcue --help
    logcue-ci --help

## What changed since the last build?

Use both Python files from the same release. No installation, account or network access is needed to analyze logs.

    python logcue_ci.py linux.log windows.log --baseline last-linux.log --baseline last-windows.log --markdown
    python logcue_ci.py linux.log windows.log --baseline last-linux.log --baseline last-windows.log -o local.json

For example, if both current logs contain the same new compiler error, the Markdown summary shows one row:

| Change | Category | Previous | Current | First occurrence |
| --- | --- | ---: | ---: | --- |
| new | compiler | 0 | 2 | File 1, line 17 |

File 1 is linux.log. To read the original context locally in PowerShell:

    $r = Get-Content -Raw local.json | ConvertFrom-Json
    $hit = $r.rows[0]
    $paths = @("linux.log", "windows.log")
    python logcue.py $paths[$hit.file-1] --line $hit.line --expect-sha256 $r.files[$hit.file-1].sha256

For GitHub Actions, after your build step has saved the logs, add this step. Keep your build's exit status intact.

~~~yaml
- name: Summarize logs
  if: always()
  shell: bash
  run: python logcue_ci.py linux.log windows.log --markdown >> "$GITHUB_STEP_SUMMARY"
~~~

* Matching lines are grouped across inputs after stripping outer whitespace, ANSI colors and leading ISO UTC timestamps. Numbers, paths and case still matter. Successful standard Rust summaries are excluded. Categories are hints.
* Without a baseline, groups are marked observed. With one, counts are compared across all files together. Absent groups are counted but have no current row. Compare equivalent jobs. Repeat --baseline for each reference file.
* By default the first 20 groups appear, prioritizing new groups. --limit changes that number. --max-groups caps distinct groups per side (default 50000). Overflow stops with exit 2. Input must decode strictly as UTF-8, gb18030 or cp1252.
* Exit 0 reports results. --fail-on-new requires a baseline and exits 1 for new groups only. Usage, read, decode and output failures exit 2. These are keyword matches, not proof that the build failed.
* Comparison Markdown omits excerpts, paths and hashes. JSON includes file digests for verification. Counts and categories can still be sensitive. Shell tracing and argument errors may expose paths. The single-file command below does include excerpts by default.

## Quick start

Run from this directory. Replace build.log with a local LF or CRLF text log.

    python logcue.py build.log --limit 5 --tail 8 -o summary.json
    python logcue.py build.log --counts-only

For a verified second look in PowerShell, reuse the first matched line and digest:

    $s = Get-Content -Raw -Encoding UTF8 summary.json | ConvertFrom-Json
    if ($s.first.Count) {
        python logcue.py build.log --line $s.first[0].line --radius 3 --expect-sha256 $s.sha256
    }

A changed file returns exit code 2 before emitting a report. Output files must be new. Use -o for UTF-8 JSON on systems where shell redirection changes the encoding.

## Rust test logs

A successful Rust test suite prints "0 failed". To keep those lines from filling the first matches, run

    python logcue.py cargo.log --skip-clean-rust --tail 0

This option excludes only full lines matching the standard successful Rust test summary with zero failures. It reports the number excluded in `skipped_clean_rust`. Mixed lines, including summaries followed by errors, still count. Original line numbers, digest, tail and context remain available. Colored or prefixed summaries may still match. Default behavior is unchanged.

## Reading results

- keyword_lines counts lines containing English or Chinese error markers. A line such as "0 errors" can match. Check the original build exit status.
- first and tail can overlap. Line numbers and start_column are one-based. The default 240-character excerpt shifts towards the first keyword on long lines. Increase --width for more detail.
- Use --encoding gb18030 or --encoding cp1252 for legacy logs. The default is utf-8. Invalid sequences are replaced and affected lines counted.
- Each scan reads the entire file once. Memory use depends on the longest line and retained excerpts. Use a completed log for reproducible results.
- Excerpts can contain credentials and personal data. Review before sharing. --counts-only excludes text and paths but includes the digest. No network requests are made.

## Contributing

Run python -m unittest discover -s tests -v from this directory. Report issues with a synthetic reproducer, Python version, operating system and expected output. Please keep private logs out of reports.
