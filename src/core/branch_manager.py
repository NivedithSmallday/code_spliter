"""Create and manage Git branches"""
import shlex
import subprocess
from pathlib import Path
from typing import List, Optional
import logging

logger = logging.getLogger(__name__)


def run(cmd: str, cwd: Optional[Path] = None, shell: bool = False) -> str:
    """Execute shell command"""
    try:
        if shell:
            p = subprocess.run(
                cmd,
                cwd=cwd,
                capture_output=True,
                text=True,
                shell=True,
                timeout=60
            )
        else:
            p = subprocess.run(
                shlex.split(cmd),
                cwd=cwd,
                capture_output=True,
                text=True,
                timeout=60
            )
        
        if p.returncode != 0:
            error_msg = f"Command failed: {cmd}\n{p.stderr.strip()}"
            logger.error(error_msg)
            raise RuntimeError(error_msg)
        return p.stdout.strip()
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"Command timeout: {cmd}")


def ensure_clean_worktree(repo_path: Path):
    """Verify git working tree is clean"""
    out = run("git status --porcelain", cwd=repo_path)
    if out:
        raise RuntimeError("Working tree is dirty")


def create_branch_with_files(
    repo_path: Path,
    base_ref: str,
    pr_head_ref: str,
    files: List[str],
    branch_name: str,
    commit_message: str,
    rebase_onto: Optional[str] = None,
    push: bool = False,
    remote: str = "origin",
):
    """Create branch with only specified files"""
    repo_path = Path(repo_path)
    ensure_clean_worktree(repo_path)
    
    logger.info(f"Creating branch {branch_name}")

    # Fetch remote
    run(f"git fetch {remote}", cwd=repo_path)
    
    # Create branch
    if not base_ref.startswith("origin/"):
        base_ref = f"origin/{base_ref}"
    
    run(f"git checkout -B {branch_name} {base_ref}", cwd=repo_path)

    # Clean state
    run("git rm -r --cached . 2>/dev/null || true", cwd=repo_path, shell=True)
    run("git reset --hard", cwd=repo_path)

    # Fetch head ref (branch or SHA)
    try:
        run(f"git fetch {remote} {pr_head_ref}", cwd=repo_path)
    except Exception:
        # Non-fatal: the ref may already be present locally (e.g. fetched earlier)
        logger.warning("Could not fetch head ref '%s' from %s", pr_head_ref, remote)

    # Use a fully-qualified ref for checkout if we were given a branch name
    checkout_ref = pr_head_ref
    if not (
        pr_head_ref.startswith(f"{remote}/") or
        pr_head_ref.startswith("refs/") or
        len(pr_head_ref) == 40  # looks like a full SHA
    ):
        checkout_ref = f"{remote}/{pr_head_ref}"

    # Checkout files
    skipped_files = []
    for f in files:
        target = repo_path / f
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            run(f"git checkout {checkout_ref} -- {shlex.quote(f)}", cwd=repo_path)
        except RuntimeError:
            skipped_files.append(f)
    
    # Commit
    quoted_files = " ".join(shlex.quote(f) for f in files if f not in skipped_files)
    did_commit = False
    if quoted_files:
        run(f"git add -- {quoted_files}", cwd=repo_path)
        status = run("git status --porcelain", cwd=repo_path)
        if status:
            run(f'git commit -m {shlex.quote(commit_message)}', cwd=repo_path)
            did_commit = True
    if not did_commit:
        # If there are no changes to commit, fail early so callers don't create empty PRs.
        raise RuntimeError(
            f"No changes to commit for branch '{branch_name}' "
            f"(all files skipped or identical to base)."
        )

    # Rebase
    if rebase_onto:
        try:
            run(f"git fetch {remote}", cwd=repo_path)
            run(f"git rebase {remote}/{rebase_onto}", cwd=repo_path)
        except Exception as e:
            logger.warning(f"Rebase failed: {e}")

    # Push
    if push:
        run(f"git push {remote} {branch_name} --force", cwd=repo_path)
        logger.info(f"Pushed {branch_name}")

    return branch_name