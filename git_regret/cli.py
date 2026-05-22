from __future__ import annotations
from pathlib import Path
import typer
from rich.console import Console
from .analyzer import analyze
from .ui import render

app = typer.Typer(name="git-regret", help="💀 Unbreak your past commits.", add_completion=False)
console = Console()

@app.command()
def run(
    path: Path = typer.Argument(default=Path("."), help="Path to git repo."),
    max_commits: int = typer.Option(200, "--max-commits", "-n"),
    copilot: bool = typer.Option(False, "--copilot", is_flag=True),
    severity: str = typer.Option("all", "--severity", "-s"),
):
    resolved = path.resolve()
    result = analyze(resolved, max_commits=max_commits)
    if severity.lower() != "all":
        sev_map = {"high": "HIGH", "medium": "MEDIUM", "low": "LOW"}
        sev_key = sev_map.get(severity.lower())
        if sev_key:
            result.patterns = [p for p in result.patterns if p.severity.value == sev_key]
    render(result, show_copilot=copilot)
    if result.error:
        raise typer.Exit(1)

def main():
    app()

if __name__ == "__main__":
    main()
