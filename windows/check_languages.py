"""Check committed Rust sources against the GitHub default branch language report."""
import json
from subprocess import check_output


def run(*args):
    return check_output(args, text=True).strip()


repo = run("gh", "repo", "view", "--json", "nameWithOwner", "--jq", ".nameWithOwner")
branch = run("gh", "api", f"repos/{repo}", "--jq", ".default_branch")
head = run("git", "rev-parse", "HEAD")
if run("gh", "api", f"repos/{repo}/commits/{branch}", "--jq", ".sha") != head:
    raise SystemExit("Run this check on the published default branch revision.")
files = run("git", "ls-tree", "-rl", head, "--", "windows").splitlines()
sizes = [int(row.split()[3]) for row in files if row.endswith(".rs")]
if not sizes:
    raise SystemExit("No committed Windows Rust files found.")
report = json.loads(run("gh", "api", f"repos/{repo}/languages"))
actual = report.get("Rust", 0)
print(f"{head[:8]}: {len(sizes)} Windows Rust files, {sum(sizes)} bytes. GitHub Rust: {actual} bytes.")
if actual < sum(sizes):
    raise SystemExit("GitHub reports fewer bytes. Check for stale statistics or excluded files.")
