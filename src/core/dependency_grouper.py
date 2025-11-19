"""Analyze file dependencies and group related files"""
import ast
from pathlib import Path
from typing import Dict, List, Set
import logging

logger = logging.getLogger(__name__)


def module_name_from_path(repo_root: Path, path: Path) -> str:
    """Convert file path to module name"""
    try:
        rel = path.relative_to(repo_root).with_suffix("")
        return ".".join(rel.parts)
    except ValueError:
        return path.stem


def parse_imports(file_path: Path) -> Set[str]:
    """Extract all imports from a Python file"""
    try:
        src = file_path.read_text(encoding="utf-8")
        tree = ast.parse(src)
    except Exception:
        return set()
    
    imports = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for n in node.names:
                imports.add(n.name)
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                imports.add(node.module)
    return imports


def build_dependency_graph(repo_root: Path, files: List[Path]) -> Dict[str, Set[str]]:
    """Build dependency graph"""
    repo_root = Path(repo_root).resolve()
    mod_to_path: Dict[str, Path] = {}
    
    for f in files:
        try:
            file_path = (repo_root / f).resolve() if not f.is_absolute() else f
            if file_path.exists():
                mod_to_path[module_name_from_path(repo_root, file_path)] = file_path
        except Exception:
            continue

    graph: Dict[str, Set[str]] = {m: set() for m in mod_to_path.keys()}

    for mod, path in mod_to_path.items():
        imports = parse_imports(path)
        for imp in imports:
            for candidate in mod_to_path:
                if (candidate == imp or 
                    candidate.startswith(imp + ".") or 
                    imp.startswith(candidate + ".")):
                    graph[mod].add(candidate)
    
    return graph


def connected_components(graph: Dict[str, Set[str]]) -> List[Set[str]]:
    """Find connected components in dependency graph"""
    visited: Set[str] = set()
    components: List[Set[str]] = []

    def dfs(node: str, comp: Set[str]):
        visited.add(node)
        comp.add(node)
        for nb in graph.get(node, ()):
            if nb not in visited:
                dfs(nb, comp)
        for src, nbrs in graph.items():
            if node in nbrs and src not in visited:
                dfs(src, comp)

    for node in graph:
        if node not in visited:
            comp: Set[str] = set()
            dfs(node, comp)
            components.append(comp)
    
    return components


def group_files_by_dependency(repo_root: Path, file_paths: List[str]) -> List[List[str]]:
    """
    Group files by import dependencies.
    Returns list of file groups where each group is a connected component.
    """
    repo_root = Path(repo_root).resolve()
    
    pfiles = []
    for p in file_paths:
        try:
            file_path = (repo_root / p).resolve()
            if file_path.exists():
                pfiles.append(file_path)
        except Exception:
            continue
    
    if not pfiles:
        return [[p] for p in file_paths]
    
    graph = build_dependency_graph(repo_root, pfiles)
    comps = connected_components(graph)
    
    mod_to_path = {
        module_name_from_path(repo_root, p): str(p.relative_to(repo_root)) 
        for p in pfiles
    }
    
    groups: List[List[str]] = []
    for comp in comps:
        grp = [mod_to_path[m] for m in comp if m in mod_to_path]
        if grp:
            groups.append(sorted(grp))
    
    # Include non-Python files
    included = set()
    for grp in groups:
        included.update(grp)
    
    for p in file_paths:
        if p not in included:
            groups.append([p])
    
    logger.info(f"Grouped {len(file_paths)} files into {len(groups)} groups")
    return groups