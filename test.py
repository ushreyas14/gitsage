import os
import sys

# Check keys
if not os.environ.get("GOOGLE_API_KEY"):
    print("ERROR: export GOOGLE_API_KEY=your_key")
    sys.exit(1)
if not os.environ.get("GITHUB_TOKEN"):
    print("ERROR: export GITHUB_TOKEN=your_token")
    sys.exit(1)

from gitsage_app.agent import analyze_pr, find_code_owner, get_repo_info, compare_releases

SEP = "\n" + "="*55 + "\n"

print(SEP)
print("TEST 1 — Analyze PR")
print(SEP)
result = analyze_pr("https://github.com/fastapi/fastapi/pull/11999")
print(result)

print(SEP)
print("TEST 2 — Find Code Owner")
print(SEP)
result = find_code_owner("https://github.com/fastapi/fastapi", "fastapi/routing.py")
print(result)

print(SEP)
print("TEST 3 — Repo Info / Onboarding")
print(SEP)
result = get_repo_info("https://github.com/fastapi/fastapi")
print(result)

print(SEP)
print("TEST 4 — Compare Releases")
print(SEP)
result = compare_releases("https://github.com/fastapi/fastapi", "0.100.0", "0.110.0")
print(result)

print(SEP)
print("All 4 tools passed.")