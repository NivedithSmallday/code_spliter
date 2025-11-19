#!/usr/bin/env python3
"""
Direct PR review script using dependency-based grouping.

Groups changed files by import dependencies, creates one branch per group
with a single squashed commit, runs static analysis, and optionally pushes/creates PRs.

Usage:
    PYTHONPATH=. python cli/review_pr.py owner repo pr_number [options]
    
Options:
    --clone-url URL          Override clone URL (default: https://github.com/owner/repo.git)
    --push                   Push created branches and create PRs
    --rebase-onto BRANCH     Rebase branches onto target branch (e.g., main)
"""
import argparse
import shutil
import subprocess
import shlex
import sys
import tempfile
from pathlib import Path

from src.core.dependency_grouper import group_files_by_dependency
from src.core.branch_manager import create_branch_with_files
from src.integrations.github_api import (
    get_pr_changed_files,
    get_pr_head_ref,
    create_pull_request,
)
from src.analysis.solid_checker import check_srp_violations, check_dry_violations


def clone_repo(owner: str, repo: str, dest: Path, head_ref: str, clone_url: str):
    """Clone repository and checkout PR head"""
    dest.mkdir(parents=True, exist_ok=True)
    cmd = f"git clone --no-checkout {clone_url} {dest}"
    subprocess.run(shlex.split(cmd), check=True, capture_output=True)
    subprocess.run(
        shlex.split(f"git -C {dest} fetch origin {shlex.quote(head_ref)}"),
        check=True,
        capture_output=True
    )
    subprocess.run(
        shlex.split(f"git -C {dest} checkout FETCH_HEAD"),
        check=True,
        capture_output=True
    )


def analyze_python_files(tmp: Path, file_group: list) -> list:
    """Run static analysis on Python files in group"""
    reports = []
    for f in file_group:
        path = tmp / f
        # Only analyze Python files
        if path.suffix != ".py":
            continue
        if not path.exists():
            continue
        try:
            code = path.read_text(encoding="utf-8")
            srp = check_srp_violations(code)
            dry = check_dry_violations(code)
            if srp or dry:
                reports.append({
                    "file": f,
                    "srp": srp,
                    "dry": dry
                })
        except Exception as e:
            reports.append({
                "file": f,
                "error": str(e)
            })
    return reports


def main():
    parser = argparse.ArgumentParser(
        description="Automated PR review with dependency-based grouping"
    )
    parser.add_argument("owner", help="Repository owner")
    parser.add_argument("repo", help="Repository name")
    parser.add_argument("pr", type=int, help="PR number")
    parser.add_argument(
        "--clone-url",
        default=None,
        help="Override clone URL"
    )
    parser.add_argument(
        "--push",
        action="store_true",
        help="Push created branches and create PRs"
    )
    parser.add_argument(
        "--rebase-onto",
        default=None,
        help="Rebase branches onto target branch (e.g., main)"
    )
    args = parser.parse_args()

    owner = args.owner
    repo = args.repo
    pr_number = args.pr

    print(f"📋 Fetching PR #{pr_number} from {owner}/{repo}...")
    
    try:
        files = get_pr_changed_files(owner, repo, pr_number)
        head = get_pr_head_ref(owner, repo, pr_number)
    except Exception as e:
        print(f"❌ Error fetching PR data: {e}")
        sys.exit(1)

    head_ref = head["head_ref"]
    base_ref = head["base_ref"]
    clone_url = args.clone_url or f"https://github.com/{owner}/{repo}.git"

    print(f"📁 Cloning repository...")
    tmp = Path(tempfile.mkdtemp(prefix="cr-review-"))
    
    try:
        clone_repo(owner, repo, tmp, head_ref, clone_url)

        print(f"🔗 Grouping {len(files)} files by dependency...")
        groups = group_files_by_dependency(tmp, files)

        print(f"✅ Found {len(groups)} dependency group(s)\n")

        created = []
        for i, grp in enumerate(groups, start=1):
            branch = f"review/{pr_number}/part-{i}"
            msg = f"chore(review): branch for functionality group {i} (from PR #{pr_number})"

            print(f"🌿 Group {i}: Creating branch '{branch}' with {len(grp)} files...")
            
            try:
                create_branch_with_files(
                    repo_path=tmp,
                    base_ref=base_ref,  # Changed: use base_ref directly, not origin/base_ref
                    pr_head_ref=head_ref,  # Changed: use head_ref directly
                    files=grp,
                    branch_name=branch,
                    commit_message=msg,
                    rebase_onto=args.rebase_onto,
                    push=args.push,
                )
            except Exception as e:
                print(f"⚠️  Warning: Failed to create branch: {e}")
                continue

            # Run static analysis
            print(f"🔍 Running static analysis on Python files...")
            reports = analyze_python_files(tmp, grp)

            if reports:
                print(f"⚠️  Found issues:")
                for r in reports:
                    if "error" in r:
                        print(f"   - {r['file']}: Error - {r['error']}")
                    else:
                        print(f"   - {r['file']}")
                        for s in r.get("srp", []):
                            print(f"     SRP: {s}")
                        for d in r.get("dry", []):
                            print(f"     DRY: {d}")
            else:
                print(f"✨ No SRP/DRY issues detected in this group's Python files.")

            created.append((branch, grp))

            if args.push:
                print(f"🚀 Creating pull request...")
                try:
                    pr = create_pull_request(
                        owner,
                        repo,
                        title=f"[Auto] Review: Group {i} from PR #{pr_number}",
                        head=branch,
                        base=base_ref,
                        body=f"Automated review branch with:\n\n" + "\n".join(f"- {f}" for f in grp),
                    )
                    print(f"✅ Created PR: {pr.get('html_url')}")
                except Exception as e:
                    print(f"❌ Error creating PR: {e}")

            print()

        print("📊 Summary:")
        for br, grp in created:
            print(f"   {br} → {len(grp)} files")

    except Exception as e:
        print(f"❌ Error: {e}")
        sys.exit(1)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()