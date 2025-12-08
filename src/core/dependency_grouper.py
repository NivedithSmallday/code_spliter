"""Analyze file dependencies and group related files across all languages"""
import ast
import re
from pathlib import Path
from typing import Dict, List, Set
import logging

logger = logging.getLogger(__name__)

# File extensions by language
LANGUAGE_EXTENSIONS = {
    '.py': 'python',
    '.js': 'javascript',
    '.ts': 'typescript',
    '.tsx': 'typescript',
    '.jsx': 'javascript',
    '.java': 'java',
    '.go': 'go',
    '.rs': 'rust',
    '.rb': 'ruby',
    '.php': 'php',
    '.cs': 'csharp',
    '.cpp': 'cpp',
    '.c': 'c',
    '.swift': 'swift',
    '.kt': 'kotlin',
}


def module_name_from_path(repo_root: Path, path: Path) -> str:
    """Convert file path to module name"""
    try:
        rel = path.relative_to(repo_root).with_suffix("")
        return ".".join(rel.parts)
    except ValueError:
        return path.stem


def get_file_language(file_path: Path) -> str:
    """Determine programming language from file extension"""
    return LANGUAGE_EXTENSIONS.get(file_path.suffix.lower(), 'unknown')


def parse_imports_python(content: str) -> Set[str]:
    """Extract imports from Python file"""
    try:
        tree = ast.parse(content)
        imports = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for n in node.names:
                    imports.add(n.name.split('.')[0])
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    imports.add(node.module.split('.')[0])
        return imports
    except Exception:
        return set()


def parse_imports_javascript(content: str) -> Set[str]:
    """Extract imports/requires from JavaScript/TypeScript file"""
    imports = set()
    es6_pattern = r"import\s+(?:{[^}]*}|\*\s+as\s+\w+|\w+)\s+from\s+['\"]([^'\"]+)['\"]"
    cjs_pattern = r"require\(['\"]([^'\"]+)['\"]\)"
    
    for match in re.finditer(es6_pattern, content):
        module = match.group(1)
        if module:
            imports.add(module.split('/')[0])
    
    for match in re.finditer(cjs_pattern, content):
        module = match.group(1)
        if module:
            imports.add(module.split('/')[0])
    
    return imports


def parse_imports_java(content: str) -> Set[str]:
    """Extract imports from Java file"""
    imports = set()
    pattern = r"import\s+([\w.]+)(?:\s*;)?"
    for match in re.finditer(pattern, content):
        module = match.group(1).split('.')[0]
        imports.add(module)
    return imports


def parse_imports_go(content: str) -> Set[str]:
    """Extract imports from Go file"""
    imports = set()
    pattern = r'import\s*\(([^)]+)\)|import\s+["\']([^"\']+)["\']'
    
    for match in re.finditer(pattern, content):
        if match.group(1):
            for line in match.group(1).split('\n'):
                line = line.strip().strip('"')
                if line:
                    imports.add(line.split('/')[-1])
        elif match.group(2):
            imports.add(match.group(2).split('/')[-1])
    
    return imports


def parse_imports_ruby(content: str) -> Set[str]:
    """Extract requires from Ruby file"""
    imports = set()
    pattern = r"require[_relative]*\s+['\"]([^'\"]+)['\"]|require\s+:([\w_]+)"
    for match in re.finditer(pattern, content):
        module = match.group(1) or match.group(2)
        if module:
            imports.add(module.split('/')[0])
    return imports


def parse_imports_php(content: str) -> Set[str]:
    """Extract requires/includes from PHP file"""
    imports = set()
    pattern = r"(?:require|include|require_once|include_once)\s+['\"]([^'\"]+)['\"]|use\s+([\\\w]+);"
    for match in re.finditer(pattern, content):
        module = match.group(1) or match.group(2)
        if module:
            imports.add(module.split('/')[0].split('\\')[0])
    return imports


def parse_imports_rust(content: str) -> Set[str]:
    """Extract use statements from Rust file"""
    imports = set()
    pattern = r"use\s+([\w:]+)(?:\s*;)?"
    for match in re.finditer(pattern, content):
        module = match.group(1).split('::')[0]
        imports.add(module)
    return imports


def parse_imports_csharp(content: str) -> Set[str]:
    """Extract using statements from C# file"""
    imports = set()
    pattern = r"using\s+([\w.]+)(?:\s*;)?"
    for match in re.finditer(pattern, content):
        module = match.group(1).split('.')[0]
        imports.add(module)
    return imports


def parse_imports(file_path: Path) -> Set[str]:
    """Extract imports from any programming language file"""
    try:
        content = file_path.read_text(encoding="utf-8")
        language = get_file_language(file_path)
        
        if language == 'python':
            return parse_imports_python(content)
        elif language in ['javascript', 'typescript']:
            return parse_imports_javascript(content)
        elif language == 'java':
            return parse_imports_java(content)
        elif language == 'go':
            return parse_imports_go(content)
        elif language == 'ruby':
            return parse_imports_ruby(content)
        elif language == 'php':
            return parse_imports_php(content)
        elif language == 'rust':
            return parse_imports_rust(content)
        elif language == 'csharp':
            return parse_imports_csharp(content)
        else:
            logger.debug(f"Language {language} not supported for analysis")
            return set()
    except Exception as e:
        logger.debug(f"Error parsing {file_path}: {e}")
        return set()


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