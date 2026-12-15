# Logcue

Find a failure in a long build log, then show the surrounding lines only if the file still matches the original SHA-256. Runs locally with Python 3.10+ and the standard library.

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
