from __future__ import annotations
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from .analyzer import AnalysisResult, RegretPattern, Severity

console = Console()

def _color(sev):
    return {"HIGH": "bold red", "MEDIUM": "bold yellow", "LOW": "bold blue"}[sev.value]

def print_header():
    console.print(Panel(
        "[bold white]git-regret[/bold white]  [red]💀[/red]\n[dim]Unbreak your past commits.[/dim]\n",
        expand=True))

def print_summary(result):
    console.rule()
    console.print(f"Scanned [bold]{result.commits_scanned}[/bold] commits in [cyan]{result.repo_path}[/cyan]")
    if not result.patterns:
        console.print("[bold green]✅ No regret patterns found! Clean history.[/bold green]")
        return
    parts = []
    if result.high_count:
        parts.append(f"[bold red]{result.high_count} HIGH[/bold red]")
    if result.medium_count:
        parts.append(f"[bold yellow]{result.medium_count} MEDIUM[/bold yellow]")
    console.print(f"Found [bold]{len(result.patterns)}[/bold] regret pattern(s):  " + "  ".join(parts))
    console.rule()

def print_pattern(p):
    console.print(Panel(f"  [{p.severity.value}] {p.emoji}  [bold]{p.label}[/bold]", expand=True))
    table = Table(box=None, show_header=False, padding=(0, 2))
    table.add_column(style="dim", width=8)
    table.add_column()
    table.add_row("Commit", f"[cyan]{p.commit.short_sha}[/cyan]  [dim]{p.commit.date.strftime('%Y-%m-%d')}[/dim]  {p.commit.author}")
    table.add_row("Message", p.commit.message)
    table.add_row("Detail", p.detail)
    console.print(table)
    console.print(f"\n  [green]💡 Fix:[/green] {p.fix_suggestion}\n")
    console.rule()

def print_copilot_prompt(result):
    if not result.patterns:
        return
    shas = list({p.commit.short_sha for p in result.patterns})[:6]
    types = result.unique_pattern_types
    prompt = (
        f"You are a senior engineer reviewing my git history.\n"
        f"I ran git-regret and found these issues:\n"
        f"- Patterns detected: {', '.join(types)}\n"
        f"- Problematic commits: {', '.join(shas)}\n\n"
        f"Please help me:\n"
        f"1. Write a plan to clean up this git history using interactive rebase\n"
        f"2. Suggest .gitignore and pre-commit hook rules to prevent these issues\n"
        f"3. Draft better commit messages for the problematic commits above\n"
        f"4. Recommend a branching strategy that would have prevented these regrets\n"
    )
    console.rule("GitHub Copilot Prompt")
    console.print(Panel(prompt, title="[bold]Copy this into GitHub Copilot Chat[/bold]", expand=True))

def render(result, show_copilot=False):
    print_header()
    if result.error:
        console.print(f"[bold red]Error:[/bold red] {result.error}")
        return
    print_summary(result)
    for p in result.patterns:
        print_pattern(p)
    if show_copilot:
        print_copilot_prompt(result)
