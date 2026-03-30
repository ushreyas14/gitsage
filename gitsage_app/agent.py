import os
import httpx
import requests
from google.adk.agents import Agent


# ── GitHub helper ──────────────────────────────────────────────────────
GH_HEADERS = {
    "Authorization": f"Bearer {os.environ.get('GITHUB_TOKEN', '')}",
    "Accept": "application/vnd.github+json"
}

def gh(url):
    r = httpx.get(url, headers=GH_HEADERS, timeout=20)
    r.raise_for_status()
    return r.json()

def parse_repo(url):
    p = url.rstrip("/").split("/")
    i = p.index("github.com")
    return p[i+1], p[i+2]

def parse_pr(url):
    p = url.rstrip("/").split("/")
    return p[-4], p[-3], p[-1]


# ── Tool 1 ─────────────────────────────────────────────────────────────
def analyze_pr(pr_url: str) -> dict:
    """Analyze a GitHub Pull Request for risk and merge readiness.
    
    Args:
        pr_url: Full GitHub PR URL e.g. https://github.com/owner/repo/pull/42
    
    Returns:
        dict with pr title, author, risk signals and changed files
    """
    try:
        owner, repo, num = parse_pr(pr_url)
        pr    = gh(f"https://api.github.com/repos/{owner}/{repo}/pulls/{num}")
        files = gh(f"https://api.github.com/repos/{owner}/{repo}/pulls/{num}/files")

        file_list = [
            {
                "file": f["filename"],
                "additions": f["additions"],
                "deletions": f["deletions"]
            }
            for f in files[:20]
        ]

        return {
            "title": pr["title"],
            "author": pr["user"]["login"],
            "changed_files": pr["changed_files"],
            "additions": pr["additions"],
            "deletions": pr["deletions"],
            "files": file_list,
            "status": "success"
        }
    except Exception as e:
        return {"error": str(e), "status": "failed"}


# ── Tool 2 ─────────────────────────────────────────────────────────────
def find_code_owner(repo_url: str, file_path: str) -> dict:
    """Find who has the most commits to a specific file in a GitHub repo.
    
    Args:
        repo_url: GitHub repo URL e.g. https://github.com/owner/repo
        file_path: Path to file inside repo e.g. src/auth/login.py
    
    Returns:
        dict with ranked list of contributors and commit counts
    """
    try:
        owner, repo = parse_repo(repo_url)
        commits = gh(
            f"https://api.github.com/repos/{owner}/{repo}/commits"
            f"?path={file_path}&per_page=20"
        )

        if not commits:
            return {"error": "No commit history found", "status": "failed"}

        counts = {}
        for c in commits:
            name = c["commit"]["author"]["name"]
            counts[name] = counts.get(name, 0) + 1

        ranked = sorted(counts.items(), key=lambda x: -x[1])
        return {
            "file": file_path,
            "repo": f"{owner}/{repo}",
            "top_contributors": [
                {"name": n, "commits": v} for n, v in ranked[:5]
            ],
            "status": "success"
        }
    except Exception as e:
        return {"error": str(e), "status": "failed"}


# ── Tool 3 ─────────────────────────────────────────────────────────────
def get_repo_info(repo_url: str) -> dict:
    """Get information about a GitHub repository for onboarding.
    
    Args:
        repo_url: GitHub repo URL e.g. https://github.com/owner/repo
    
    Returns:
        dict with repo description, languages, stars and README excerpt
    """
    try:
        owner, repo = parse_repo(repo_url)
        meta  = gh(f"https://api.github.com/repos/{owner}/{repo}")
        langs = gh(f"https://api.github.com/repos/{owner}/{repo}/languages")

        readme = ""
        for branch in ["main", "master"]:
            r = httpx.get(
                f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/README.md",
                timeout=10
            )
            if r.status_code == 200:
                readme = r.text[:2000]
                break

        return {
            "name": f"{owner}/{repo}",
            "description": meta.get("description", "N/A"),
            "stars": meta.get("stargazers_count", 0),
            "languages": list(langs.keys()),
            "readme_excerpt": readme or "No README found",
            "status": "success"
        }
    except Exception as e:
        return {"error": str(e), "status": "failed"}


# ── Tool 4 ─────────────────────────────────────────────────────────────
def compare_releases(repo_url: str, base_tag: str, head_tag: str) -> dict:
    """Compare two release tags in a GitHub repo to find breaking changes.
    
    Args:
        repo_url: GitHub repo URL e.g. https://github.com/owner/repo
        base_tag: Older version tag e.g. v1.0.0
        head_tag: Newer version tag e.g. v2.0.0
    
    Returns:
        dict with commit messages and changed files between the two versions
    """
    try:
        owner, repo = parse_repo(repo_url)
        cmp = gh(
            f"https://api.github.com/repos/{owner}/{repo}/compare/{base_tag}...{head_tag}"
        )

        files   = cmp.get("files", [])[:12]
        commits = cmp.get("commits", [])

        return {
            "repo": f"{owner}/{repo}",
            "from": base_tag,
            "to": head_tag,
            "total_commits": len(commits),
            "commit_messages": [
                c["commit"]["message"].splitlines()[0]
                for c in commits[:15]
            ],
            "changed_files": [
                {
                    "file": f["filename"],
                    "additions": f["additions"],
                    "deletions": f["deletions"],
                    "patch": f.get("patch", "")[:300]
                }
                for f in files
            ],
            "status": "success"
        }
    except Exception as e:
        return {"error": str(e), "status": "failed"}


# ── ADK Agent ──────────────────────────────────────────────────────────
root_agent = Agent(
    name="gitsage_app",
    model="gemini-2.0-flash-001",
    description="GitSage is an AI agent that helps developers with GitHub code review, PR analysis, finding code owners, repo onboarding, and detecting breaking changes between releases.",
    instruction="""You are GitSage, an AI GitHub intelligence agent that helps developers.

You have 4 tools available:
1. analyze_pr(pr_url) — fetch and analyze a GitHub PR for risk signals
2. find_code_owner(repo_url, file_path) — find who knows a file best
3. get_repo_info(repo_url) — get repo details for onboarding
4. compare_releases(repo_url, base_tag, head_tag) — compare two versions

IMPORTANT: Always call the right tool first to get real data, then give your analysis based on that data.

For PR analysis: call analyze_pr, then explain the risk level, dangerous files, and whether it's safe to merge.
For code ownership: call find_code_owner, then explain who should review and bus factor risk.
For onboarding: call get_repo_info, then write a beginner guide based on the real data.
For breaking changes: call compare_releases, then list what broke and how to migrate.

Be concise, practical, and give actionable advice.""",
    tools=[analyze_pr, find_code_owner, get_repo_info, compare_releases],
)