"""Fail if tracked (or staged) files include raw pilot data, local databases or secrets.

Usage:
    python tools/check_repo_hygiene.py           # files tracked by git (CI)
    python tools/check_repo_hygiene.py --staged  # files staged for the next commit

Prints file paths and rule names only, never matched content.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import PurePosixPath

FORBIDDEN_PATH_RULES = [
    ("private directory", re.compile(r"(^|/)private/")),
    ("raw pack file", re.compile(r"(^|/)(ndr_events|sample_conversations)\.jsonl$")),
    ("pack documents", re.compile(r"(^|/)(client_brief|kickoff_transcript)\.md$")),
    ("jsonl data", re.compile(r"\.jsonl$(?<!\.synthetic\.jsonl)")),
    ("env file", re.compile(r"(^|/)\.env($|\.)(?!example$)")),
    ("local database", re.compile(r"\.(db|sqlite3?)$")),
    ("key material", re.compile(r"\.(pem|key|p12|pfx)$")),
    ("trace or capture", re.compile(r"\.(har|pcap)$")),
    ("predictions", re.compile(r"(^|/)predictions[^/]*$")),
]

SECRET_CONTENT_RULES = [
    ("private key block", re.compile(rb"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("bearer token literal", re.compile(rb"Bearer\s+[A-Za-z0-9_\-\.]{24,}")),
    ("aws access key", re.compile(rb"AKIA[0-9A-Z]{16}")),
    ("openai-style key", re.compile(rb"\bsk-[A-Za-z0-9_\-]{20,}")),
    ("github token", re.compile(rb"\bgh[pousr]_[A-Za-z0-9]{30,}")),
    ("indian mobile number", re.compile(rb"(?<![\w\-])(?:\+91[\s\-]?)?[6-9]\d{9}(?![\w\-])")),
]

# Synthetic canaries used by tests are allowed to look like phone numbers.
ALLOWED_CONTENT_PATHS = re.compile(r"^(backend/tests/|tools/check_repo_hygiene\.py$)")
SKIP_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".ico", ".woff", ".woff2", ".pdf"}
LOCKFILES = {"package-lock.json", "requirements.txt", "requirements-dev.txt"}


def list_files(staged: bool) -> list[str]:
    cmd = ["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR"] if staged else ["git", "ls-files"]
    out = subprocess.run(cmd, capture_output=True, text=True, check=True).stdout
    return [line.strip() for line in out.splitlines() if line.strip()]


def main(argv: list[str]) -> int:
    staged = "--staged" in argv
    files = list_files(staged)
    problems: list[str] = []
    for path in files:
        for name, rule in FORBIDDEN_PATH_RULES:
            if rule.search(path):
                problems.append(f"{path}: {name}")
        p = PurePosixPath(path)
        if p.suffix.lower() in SKIP_SUFFIXES or p.name in LOCKFILES or ALLOWED_CONTENT_PATHS.match(path):
            continue
        try:
            data = open(path, "rb").read()
        except OSError:
            continue
        for name, rule in SECRET_CONTENT_RULES:
            if rule.search(data):
                problems.append(f"{path}: {name}")
    scope = "staged" if staged else "tracked"
    if problems:
        print(f"Hygiene check FAILED ({len(problems)} finding(s) in {len(files)} {scope} files):")
        for line in problems:
            print("  -", line)
        return 1
    print(f"Hygiene check passed: {len(files)} {scope} files, 0 findings")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
