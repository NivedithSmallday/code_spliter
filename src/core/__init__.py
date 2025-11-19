"""Core branching logic"""
from .dependency_grouper import group_files_by_dependency
from .branch_manager import create_branch_with_files

__all__ = ["group_files_by_dependency", "create_branch_with_files"]