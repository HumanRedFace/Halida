"""Uji kemurnian lapisan domain.

Ini bukan tes gaya-gayaan: berkas ini GAGAL bila ada yang menambahkan
import framework ke lapisan domain, sehingga aturan arsitektur ditegakkan
otomatis di CI.
"""

from __future__ import annotations

import ast
from pathlib import Path

DOMAIN_ROOT = Path(__file__).resolve().parents[1] / "app" / "domain"

FORBIDDEN_ROOTS = {
    "fastapi",
    "starlette",
    "pydantic",
    "pydantic_settings",
    "sklearn",
    "pandas",
    "numpy",
    "joblib",
    "scipy",
    "sqlalchemy",
    "requests",
    "httpx",
    "uvicorn",
}


def _domain_files() -> list[Path]:
    return sorted(path for path in DOMAIN_ROOT.rglob("*.py") if path.name != "__init__.py")


def test_domain_files_exist() -> None:
    assert _domain_files(), "Lapisan domain tidak ditemukan."


def test_no_framework_imports_in_domain() -> None:
    violations: list[str] = []
    for path in _domain_files():
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            module = None
            if isinstance(node, ast.Import):
                module = node.names[0].name
            elif isinstance(node, ast.ImportFrom) and node.module:
                module = node.module
            if module and module.split(".")[0] in FORBIDDEN_ROOTS:
                violations.append(f"{path.name}: import {module}")

    assert not violations, "Domain tercemar import framework:\n" + "\n".join(violations)


def test_domain_does_not_import_other_layers() -> None:
    violations: list[str] = []
    for path in _domain_files():
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                if node.module.startswith(("app.application", "app.infrastructure", "app.interface")):
                    violations.append(f"{path.name}: {node.module}")
    assert not violations, "Domain bergantung pada lapisan luar:\n" + "\n".join(violations)
