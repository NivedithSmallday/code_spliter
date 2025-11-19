"""Static code quality analysis (SOLID principles)"""
import ast
from typing import List


def check_srp_violations(code: str) -> List[str]:
    """
    Check Single Responsibility Principle (SRP) violations.
    Flags classes with too many methods (> 7).
    """
    violations = []
    try:
        tree = ast.parse(code)
    except Exception as e:
        return [f"Failed to parse code for SRP analysis: {e}"]

    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            methods = [n for n in node.body if isinstance(n, ast.FunctionDef)]
            if len(methods) > 7:
                violations.append(
                    f"Class '{node.name}' has {len(methods)} methods. "
                    f"Consider splitting responsibilities."
                )
    
    return violations


def check_dry_violations(code: str) -> List[str]:
    """
    Check DRY (Don't Repeat Yourself) violations.
    Flags functions with identical logic.
    """
    violations = []
    try:
        tree = ast.parse(code)
    except Exception as e:
        return [f"Failed to parse code for DRY analysis: {e}"]

    function_bodies = {}

    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            # Create dump of function body for comparison
            body_dump = ast.dump(
                ast.Module(body=node.body, type_ignores=[]),
                include_attributes=False
            )
            if body_dump in function_bodies:
                violations.append(
                    f"Functions '{node.name}' and '{function_bodies[body_dump]}' "
                    f"have duplicate logic. Consider extracting common functionality."
                )
            else:
                function_bodies[body_dump] = node.name

    return violations