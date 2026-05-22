# git-regret 💀

> Unbreak your past commits. Find git history regret patterns before they haunt you.

[![Python](https://img.shields.io/badge/python-3.10+-blue.svg)](https://python.org)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

## Install

```bash
pip install git-regret
```

## Usage

```bash
git-regret                    # scan current repo
git-regret --copilot          # + Copilot prompt at end
git-regret --severity high    # only HIGH issues
git-regret /path/to/repo      # different repo
```

## What it detects

| Pattern | Severity |
|---|---|
| 🔑 Hardcoded secrets | HIGH |
| 🐘 Giant commits | HIGH/MED |
| 🔗 Fix chains | HIGH |
| 🚧 WIP commits | MEDIUM |
| 😬 Regret messages | MEDIUM |

Built with Typer · Rich · GitHub Copilot
