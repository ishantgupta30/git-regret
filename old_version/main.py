import subprocess
import sys

# wip - trying to add secret detection
# TODO: this crashes on big repos lol

def run_audit(path="."):
    result = subprocess.run(
        ["git", "log", "--oneline", "-20"],
        cwd=path, capture_output=True, text=True
    )
    if result.returncode != 0:
        print("not a git repo")
        return

    commits = result.stdout.strip().splitlines()
    print(f"checking {len(commits)} commits...")
    for line in commits:
        sha = line.split()[0]
        msg = " ".join(line.split()[1:])
        if "wip" in msg.lower():
            print(f"bad commit: {sha} — {msg}")
        # TODO secret detection here

if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else "."
    run_audit(path)
