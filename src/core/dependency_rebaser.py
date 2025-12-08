"""High-level helper for dependency grouping with branch rebasing."""
from __future__ import annotations

from collections import defaultdict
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
        """
        Group files into dependency-aware clusters with extra heuristics:
        - All supported languages (Python, Java, JavaScript, Go, PHP, Rust, C#, etc.) use import graph clustering.
        - Non-code files are grouped by directory/functionality (docker, support).
        - __init__.py files attach to their package group instead of creating single-file branches.
        """
        DOCKER_FILE_NAMES = {
            "dockerfile",
            "docker-compose.yml",
            "docker-compose.yaml",
            "ngrok.yml",
        }
        SUPPORT_FILE_NAMES = {
            ".env",
            ".env.sample",
            ".gitignore",
            "requirements.txt",
            "setup.sh",
            "start-server.sh",
            "policies.json",
            "get-ngrok-url.sh",
        }
        
        # Supported code file extensions
        CODE_EXTENSIONS = {
            '.py', '.js', '.ts', '.tsx', '.jsx', '.java', '.go', '.rs', 
            '.rb', '.php', '.cs', '.cpp', '.c', '.swift', '.kt'
        }

        docker_files: List[str] = []
        support_files: List[str] = []
        init_files: List[str] = []
        code_files: List[str] = []
        other_files: List[str] = []

        for f in files:
            path = Path(f)
            name_lower = path.name.lower()
            full_lower = str(path).lower()

            if path.name == "__init__.py":
                init_files.append(f)
            elif (
                name_lower in DOCKER_FILE_NAMES
                or "docker" in full_lower
                or "ngrok" in full_lower
            ):
                docker_files.append(f)
            elif name_lower in SUPPORT_FILE_NAMES:
                support_files.append(f)
            elif path.suffix.lower() in CODE_EXTENSIONS:
                code_files.append(f)
            else:
                other_files.append(f)

        groups: List[List[str]] = []

        # Analyze all code files using dependency grouping (works for all languages now)
        if code_files:
            code_groups = group_files_by_dependency(self.repo_root, code_files)
            groups.extend(code_groups)

        # Group non-code files by directory
        if other_files:
            by_dir: Dict[str, List[str]] = defaultdict(list)
            for f in other_files:
                parent = str(Path(f).parent)
                by_dir[parent].append(f)
            groups.extend(sorted(files_in_dir) for files_in_dir in by_dir.values())

        def attach_init_file(init_file: str) -> bool:
            parent_dir = str(Path(init_file).parent)
            for grp in groups:
                if any(str(Path(existing).parent) == parent_dir for existing in grp):
                    grp.append(init_file)
                    return True
            return False

        leftover_init = []
        for init_file in init_files:
            if not attach_init_file(init_file):
                leftover_init.append(init_file)

        if docker_files:
            groups.append(sorted(docker_files))

        combined_support = support_files + leftover_init
        if combined_support:
            groups.append(sorted(combined_support))

        # Deduplicate and enforce deterministic ordering
        seen = set()
        final_groups: List[List[str]] = []
        for grp in groups:
            unique = []
            for f in grp:
                if f not in seen:
                    seen.add(f)
                    unique.append(f)
            if unique:
                final_groups.append(sorted(unique))

        merged_groups = self._enforce_group_size(final_groups, max_size=7)
        merged_groups = self._merge_small_groups(merged_groups)

        logger.info(
            "DependencyRebaseManager grouped %s files into %s clusters",
            len(files),
            len(merged_groups),
        )
        return merged_groups

    @staticmethod
    def _enforce_group_size(groups: List[List[str]], max_size: int) -> List[List[str]]:
        """Split oversized groups into chunks to keep branches manageable."""
        chunked: List[List[str]] = []
        for grp in groups:
            if len(grp) <= max_size:
                chunked.append(grp)
                continue

            for i in range(0, len(grp), max_size):
                chunk = grp[i : i + max_size]
                chunked.append(chunk)
        return chunked

    @staticmethod
    def _merge_small_groups(groups: List[List[str]], min_size: int = 2, max_misc_size: int = 7) -> List[List[str]]:
        """
        Merge very small groups (typically singletons) into a shared "misc" group
        to reduce branch explosion for repos with lots of tiny, unrelated files.
        """
        merged: List[List[str]] = []
        misc: List[str] = []

        for grp in groups:
            if len(grp) < min_size:
                misc.extend(grp)
            else:
                merged.append(grp)

        if misc:
            for i in range(0, len(misc), max_misc_size):
                merged.append(sorted(misc[i : i + max_misc_size]))

        return merged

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


