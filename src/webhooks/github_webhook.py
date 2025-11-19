"""GitHub webhook handler"""
import hmac
import hashlib
from typing import Dict, Any, Optional
import logging

from src.config import settings

logger = logging.getLogger(__name__)


def verify_github_signature(payload_body: bytes, signature_header: str) -> bool:
    """Verify GitHub webhook signature"""
    if not settings.github_webhook_secret:
        logger.warning("GITHUB_WEBHOOK_SECRET not set, skipping signature verification")
        return True
    
    hash_object = hmac.new(
        settings.github_webhook_secret.encode(),
        msg=payload_body,
        digestmod=hashlib.sha256
    )
    expected_signature = "sha256=" + hash_object.hexdigest()
    return hmac.compare_digest(expected_signature, signature_header)


def parse_webhook_payload(payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Extract PR information from webhook payload"""
    if "pull_request" not in payload:
        return None
    
    pr = payload["pull_request"]
    action = payload.get("action")
    
    return {
        "action": action,
        "pr_number": pr["number"],
        "owner": pr["base"]["repo"]["owner"]["login"],
        "repo": pr["base"]["repo"]["name"],
        "head_ref": pr["head"]["ref"],
        "base_ref": pr["base"]["ref"],
        "files_changed": pr.get("changed_files", 0),
        "clone_url": pr["head"]["repo"]["clone_url"] if pr["head"]["repo"] else pr["base"]["repo"]["clone_url"],
        "pr_url": pr["html_url"],
        "pr_title": pr["title"]
    }


def should_process_pr(pr_info: Dict[str, Any]) -> bool:
    """Determine if PR should be split"""
    # Only process opened, synchronize, and reopened PRs
    if pr_info["action"] not in ["opened", "synchronize", "reopened"]:
        return False
    
    # Process if files >= threshold
    should_split = pr_info["files_changed"] >= settings.pr_file_threshold
    
    if should_split:
        logger.info(
            f"PR #{pr_info['pr_number']} has {pr_info['files_changed']} files "
            f"(threshold: {settings.pr_file_threshold}) - WILL SPLIT"
        )
    else:
        logger.info(
            f"PR #{pr_info['pr_number']} has {pr_info['files_changed']} files "
            f"(threshold: {settings.pr_file_threshold}) - SKIPPING"
        )
    
    return should_split