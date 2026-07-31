import ast
import subprocess
from pathlib import Path


def changed_files(base_sha: str, head_sha: str, repo_root: Path) -> list[Path]:
    out = subprocess.run(
        ["git", "diff", "--name-only", base_sha, head_sha],
        cwd=repo_root, capture_output=True, text=True, check=True,
    )
    return [repo_root / line for line in out.stdout.splitlines() if line.endswith(".py")]


def import_neighbors(file_path: Path, repo_root: Path) -> set[Path]:
    """Single-hop: files imported by file_path, resolved within repo_root."""
    neighbors: set[Path] = set()
    try:
        tree = ast.parse(file_path.read_text())
    except (SyntaxError, FileNotFoundError):
        return neighbors
    for node in ast.walk(tree):
        module = None
        if isinstance(node, ast.ImportFrom) and node.module:
            module = node.module
        elif isinstance(node, ast.Import):
            for alias in node.names:
                module = alias.name
                break
        if not module:
            continue
        candidate = repo_root / (module.replace(".", "/") + ".py")
        if candidate.exists():
            neighbors.add(candidate)
    return neighbors


def scoped_file_set(base_sha: str, head_sha: str, repo_root: Path) -> list[Path]:
    changed = changed_files(base_sha, head_sha, repo_root)
    scoped = set(changed)
    for f in changed:
        scoped |= import_neighbors(f, repo_root)
    return sorted(scoped)
