"""GitHub API integration"""
from typing import Dict, List, Optional
import logging

import requests

from src.config import settings

logger = logging.getLogger(__name__)

GITHUB_API = "https://api.github.com"


def github_headers() -> Dict[str, str]:
    """Get GitHub API headers with authentication token from settings (.env)."""
    token = settings.github_token
    if not token:
        raise RuntimeError("GITHUB_TOKEN environment variable is required")
    return {
        "Authorization": f"token {token}",
        "Accept": "application/vnd.github.v3+json"
    }


def get_pr_changed_files(owner: str, repo: str, pr_number: int) -> List[str]:
    """Get list of files changed in a PR"""
    url = f"{GITHUB_API}/repos/{owner}/{repo}/pulls/{pr_number}/files"
    hdrs = github_headers()
    files = []
    page = 1
    
    while True:
        try:
            r = requests.get(
                url,
                headers=hdrs,
                params={"page": page, "per_page": 100},
                timeout=30
            )
            r.raise_for_status()
            data = r.json()
            if not data:
                break
            for item in data:
                if item.get("filename"):
                    files.append(item["filename"])
            page += 1
        except Exception as e:
            logger.error(f"Error fetching PR files: {e}")
            break
    
    logger.info(f"Fetched {len(files)} files from PR #{pr_number}")
    return files


def create_pull_request(
    owner: str,
    repo: str,
    title: str,
    head: str,
    base: str,
    body: Optional[str] = None
) -> Dict:
    """Create a new pull request"""
    url = f"{GITHUB_API}/repos/{owner}/{repo}/pulls"
    payload = {
        "title": title,
        "head": head,
        "base": base,
        "body": body or ""
    }
    try:
        r = requests.post(url, headers=github_headers(), json=payload, timeout=30)
        r.raise_for_status()
        pr_data = r.json()
        logger.info(f"Created PR #{pr_data.get('number')}: {pr_data.get('html_url')}")
        return pr_data
    except Exception as e:
        logger.error(f"Error creating PR: {e}")
        raise


def get_pr_head_ref(owner: str, repo: str, pr_number: int) -> Dict[str, str]:
    """
    Get head and base refs for a pull request.

    Returns:
        {
            "head_ref": "<branch-or-ref-for-PR-head>",
            "base_ref": "<branch-or-ref-PR-targets>",
        }
    """
    url = f"{GITHUB_API}/repos/{owner}/{repo}/pulls/{pr_number}"
    try:
        r = requests.get(url, headers=github_headers(), timeout=30)
        r.raise_for_status()
        data = r.json()
        head_ref = data["head"]["ref"]
        base_ref = data["base"]["ref"]
        return {"head_ref": head_ref, "base_ref": base_ref}
    except Exception as e:
        logger.error(f"Error fetching PR head/base refs: {e}")
        raise


def post_comment_on_pr(owner: str, repo: str, pr_number: int, comment: str):
    """Post a comment on a PR"""
    url = f"{GITHUB_API}/repos/{owner}/{repo}/issues/{pr_number}/comments"
    payload = {"body": comment}
    try:
        r = requests.post(url, headers=github_headers(), json=payload, timeout=30)
        r.raise_for_status()
        logger.info(f"Posted comment on PR #{pr_number}")
        return r.json()
    except Exception as e:
        logger.error(f"Error posting comment: {e}")
        raise