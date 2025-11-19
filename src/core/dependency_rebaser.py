"""High-level helper for dependency grouping with branch rebasing."""
from __future__ import annotations

from pathlib import Path
from typing import Callable, Dict, List, Optional
import logging

from src.core.dependency_grouper import group_files_by_dependency
from src.core.branch_manager import create_branch_with_files

logger = logging.getLogger(__name__)


class DependencyRebaseManager:
    """
    Provide a cohesive API to:
    1. Group files by dependency graph.
    2. Create rebased branches per group.
    """

    def __init__(
        self,
        repo_root: Path,
        base_ref: str,
        pr_head_ref: str,
        remote: str = "origin",
    ):
        self.repo_root = Path(repo_root)
        self.base_ref = base_ref
        self.pr_head_ref = pr_head_ref
        self.remote = remote

    def group_files(self, files: List[str]) -> List[List[str]]:
        """Group a flat file list into dependency-aware clusters."""
        grouped = group_files_by_dependency(self.repo_root, files)
        logger.info(
            "DependencyRebaseManager grouped %s files into %s clusters",
            len(files),
            len(grouped),
        )
        return grouped

    def create_branch_for_group(
        self,
        files: List[str],
        branch_name: str,
        commit_message: str,
        rebase_onto: Optional[str] = None,
        push: bool = True,
    ) -> str:
        """
        Create a branch that only includes the provided files, rebase if requested,
        and push upstream depending on `push`.
        """
        logger.info(
            "Creating dependency branch '%s' with %s files (rebase onto: %s)",
            branch_name,
            len(files),
            rebase_onto,
        )
        return create_branch_with_files(
            repo_path=self.repo_root,
            base_ref=self.base_ref,
            pr_head_ref=self.pr_head_ref,
            files=files,
            branch_name=branch_name,
            commit_message=commit_message,
            rebase_onto=rebase_onto,
            push=push,
            remote=self.remote,
        )


def build_group_metadata(
    groups: List[List[str]],
    branch_name_fn: Callable[[int, List[str]], str],
    commit_message_fn: Callable[[int, List[str]], str],
) -> List[Dict[str, str]]:
    """
    Helper to map each dependency group into metadata describing the target branch name
    and commit message to be used downstream.
    """
    metadata: List[Dict[str, str]] = []
    for index, files in enumerate(groups, start=1):
        metadata.append(
            {
                "group_index": index,
                "branch_name": branch_name_fn(index, files),
                "commit_message": commit_message_fn(index, files),
            }
        )
    return metadata


