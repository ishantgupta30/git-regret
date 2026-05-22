"""
analyzer.py — Core git history analysis engine for git-regret.
"""
from __future__ import annotations
import re
import subprocess
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path

class Severity(Enum):
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"

class PatternType(Enum):
    SECRET = "secret"
    WIP_COMMIT = "wip_commit"
    GIANT_COMMIT = "giant_commit"
    REGRET_MESSAGE = "regret_message"
    DEAD_CODE = "dead_code"
    FIX_CHAIN = "fix_chain"

SECRET_PATTERNS = [
    re.compile(r"(api[_-]?key|apikey)\s*=\s*['\"]?[\w\-]{8,}", re.I),
    re.compile(r"(secret[_-]?key|secret)\s*=\s*['\"]?[\w\-]{8,}", re.I),
    re.compile(r"(password|passwd|pwd)\s*=\s*['\"]?\S{4,}", re.I),
    re.compile(r"(token)\s*=\s*['\"]?[\w\-]{8,}", re.I),
    re.compile(r"sk_live_[a-zA-Z0-9]{24,}", re.I),
    re.compile(r"AKIA[A-Z0-9]{16}"),
    re.compile(r"ghp_[a-zA-Z0-9]{36}"),
    re.compile(r"-----BEGIN (RSA |EC )?PRIVATE KEY-----"),
    re.compile(r"(mongodb|postgres|mysql):\/\/\S+:\S+@\S+", re.I),
]

WIP_PATTERNS = [
    re.compile(r"^wip\b", re.I),
    re.compile(r"\bwip\b", re.I),
    re.compile(r"^temp\b", re.I),
    re.compile(r"^draft\b", re.I),
    re.compile(r"\bdo not merge\b", re.I),
]

REGRET_MESSAGE_PATTERNS = [
    re.compile(r"^fix fix", re.I),
    re.compile(r"\bforgot\b", re.I),
    re.compile(r"^oops\b", re.I),
    re.compile(r"\bwhoops\b", re.I),
    re.compile(r"^omg\b", re.I),
    re.compile(r"^\.{3,}$"),
    re.compile(r"^(lol|lmao)\b", re.I),
    re.compile(r"debug (stuff|test|log)", re.I),
]

GIANT_COMMIT_LINE_THRESHOLD = 500
GIANT_COMMIT_FILE_THRESHOLD = 20
FIX_CHAIN_PATTERN = re.compile(r"^(fix|hotfix|bugfix|patch):?\s+(.+)$", re.I)

@dataclass
class CommitInfo:
    sha: str
    short_sha: str
    message: str
    author: str
    date: datetime
    files_changed: int = 0
    lines_added: int = 0
    lines_deleted: int = 0

    @property
    def total_lines_changed(self):
        return self.lines_added + self.lines_deleted

@dataclass
class RegretPattern:
    pattern_type: PatternType
    severity: Severity
    commit: CommitInfo
    detail: str
    fix_suggestion: str
    emoji: str = "😬"

    @property
    def label(self):
        return self.pattern_type.value.replace("_", " ").title()

@dataclass
class AnalysisResult:
    repo_path: Path
    commits_scanned: int
    patterns: list = field(default_factory=list)
    error: str | None = None

    @property
    def high_count(self):
        return sum(1 for p in self.patterns if p.severity == Severity.HIGH)

    @property
    def medium_count(self):
        return sum(1 for p in self.patterns if p.severity == Severity.MEDIUM)

    @property
    def unique_pattern_types(self):
        seen = set()
        result = []
        for p in self.patterns:
            if p.pattern_type.value not in seen:
                seen.add(p.pattern_type.value)
                result.append(p.pattern_type.value.replace("_", " "))
        return result

def _run_git(args, cwd):
    try:
        result = subprocess.run(
            ["git"] + args, cwd=str(cwd),
            capture_output=True, text=True, timeout=30,
        )
        return result.stdout, result.stderr, result.returncode
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return "", "error", 1

def is_git_repo(path):
    _, _, rc = _run_git(["rev-parse", "--is-inside-work-tree"], path)
    return rc == 0

def get_commits(path, max_commits=200):
    fmt = "%H|%h|%s|%an|%aI"
    stdout, _, rc = _run_git(["log", f"--max-count={max_commits}", f"--format={fmt}"], path)
    if rc != 0:
        return []
    commits = []
    for line in stdout.strip().splitlines():
        parts = line.split("|", 4)
        if len(parts) < 5:
            continue
        sha, short_sha, message, author, date_str = parts
        try:
            date = datetime.fromisoformat(date_str)
        except ValueError:
            date = datetime.now()
        commits.append(CommitInfo(sha=sha, short_sha=short_sha,
            message=message.strip(), author=author, date=date))
    for commit in commits:
        _enrich_diff_stats(commit, path)
    return commits

def _enrich_diff_stats(commit, path):
    stdout, _, rc = _run_git(["show", "--stat", "--format=", commit.sha], path)
    if rc != 0:
        return
    for line in stdout.splitlines():
        m = re.search(r"(\d+) files? changed", line)
        if m:
            commit.files_changed = int(m.group(1))
        m = re.search(r"(\d+) insertion", line)
        if m:
            commit.lines_added = int(m.group(1))
        m = re.search(r"(\d+) deletion", line)
        if m:
            commit.lines_deleted = int(m.group(1))

def get_commit_diff(commit, path):
    stdout, _, _ = _run_git(["show", "--unified=0", commit.sha], path)
    return stdout

def detect_secrets(commit, path):
    diff = get_commit_diff(commit, path)
    found = []
    matched = set()
    for line in diff.splitlines():
        if not line.startswith("+") or line.startswith("+++"):
            continue
        for pat in SECRET_PATTERNS:
            m = pat.search(line)
            if m and m.group(0) not in matched:
                matched.add(m.group(0))
                found.append(RegretPattern(
                    pattern_type=PatternType.SECRET, severity=Severity.HIGH,
                    commit=commit, detail=f"Possible credential: `{m.group(0)[:60]}`",
                    fix_suggestion="Remove the secret, rotate it immediately, use env vars instead.",
                    emoji="🔑"))
    return found

def detect_wip(commit):
    for pat in WIP_PATTERNS:
        if pat.search(commit.message):
            return [RegretPattern(
                pattern_type=PatternType.WIP_COMMIT, severity=Severity.MEDIUM,
                commit=commit, detail=f'Message "{commit.message}" — WIP commit shipped',
                fix_suggestion="Use git stash or a feature branch for unfinished work.",
                emoji="🚧")]
    return []

def detect_giant_commit(commit):
    total = commit.total_lines_changed
    if total >= GIANT_COMMIT_LINE_THRESHOLD or commit.files_changed >= GIANT_COMMIT_FILE_THRESHOLD:
        severity = Severity.HIGH if total >= 1000 or commit.files_changed >= 30 else Severity.MEDIUM
        return [RegretPattern(
            pattern_type=PatternType.GIANT_COMMIT, severity=severity,
            commit=commit, detail=f"{total} lines changed across {commit.files_changed} file(s)",
            fix_suggestion="Split into logical units. A good commit fits in your head.",
            emoji="🐘")]
    return []

def detect_regret_message(commit):
    for pat in REGRET_MESSAGE_PATTERNS:
        if pat.search(commit.message):
            return [RegretPattern(
                pattern_type=PatternType.REGRET_MESSAGE, severity=Severity.MEDIUM,
                commit=commit, detail=f'Message "{commit.message}" — low quality message',
                fix_suggestion="Write commit messages as: <type>: <what> + <why>.",
                emoji="😬")]
    return []

def detect_fix_chains(commits):
    patterns = []
    fix_run = []
    for commit in commits:
        if FIX_CHAIN_PATTERN.match(commit.message):
            fix_run.append(commit)
        else:
            if len(fix_run) >= 3:
                patterns.append(RegretPattern(
                    pattern_type=PatternType.FIX_CHAIN, severity=Severity.HIGH,
                    commit=fix_run[0],
                    detail=f"Fix chain of {len(fix_run)} consecutive fix commits",
                    fix_suggestion="Squash with `git rebase -i` and write one clear commit.",
                    emoji="🔗"))
            fix_run = []
    if len(fix_run) >= 3:
        patterns.append(RegretPattern(
            pattern_type=PatternType.FIX_CHAIN, severity=Severity.HIGH,
            commit=fix_run[0],
            detail=f"Fix chain of {len(fix_run)} consecutive fix commits",
            fix_suggestion="Squash with `git rebase -i` and write one clear commit.",
            emoji="🔗"))
    return patterns

def analyze(path, max_commits=200):
    if not path.exists():
        return AnalysisResult(repo_path=path, commits_scanned=0,
            error=f"Path does not exist: {path}")
    if not is_git_repo(path):
        return AnalysisResult(repo_path=path, commits_scanned=0,
            error=f"Not a git repository: {path}")
    commits = get_commits(path, max_commits=max_commits)
    if not commits:
        return AnalysisResult(repo_path=path, commits_scanned=0,
            error="No commits found.")
    patterns = []
    for commit in commits:
        patterns.extend(detect_secrets(commit, path))
        patterns.extend(detect_wip(commit))
        patterns.extend(detect_giant_commit(commit))
        patterns.extend(detect_regret_message(commit))
    patterns.extend(detect_fix_chains(commits))
    sev_order = {Severity.HIGH: 0, Severity.MEDIUM: 1, Severity.LOW: 2}
    patterns.sort(key=lambda p: sev_order[p.severity])
    return AnalysisResult(repo_path=path, commits_scanned=len(commits), patterns=patterns)
