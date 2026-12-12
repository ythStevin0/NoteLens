"""Base extractor utilities and supported file discovery."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Iterable

SUPPORTED_DOC_EXTENSIONS: dict[str, str] = {
    ".pdf": "pdf",
    ".docx": "docx",
    ".pptx": "pptx",
    ".txt": "txt",
    ".md": "md",
    ".markdown": "md",
    ".png": "image",
    ".jpg": "image",
    ".jpeg": "image",
    ".webp": "image",
    ".bmp": "image",
    ".tif": "image",
    ".tiff": "image",
}

SKIP_DIR_NAMES = {".notelens", ".git", "__pycache__", ".venv", "node_modules"}


def classify_file_type(path: Path) -> str | None:
    """Return canonical NoteLens file type for a file path, or None if unsupported."""
    return SUPPORTED_DOC_EXTENSIONS.get(path.suffix.lower())


def compute_file_sha256(path: Path, chunk_size: int = 1024 * 1024) -> str:
    """Compute SHA-256 hex digest of a file incrementally."""
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            block = fh.read(chunk_size)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def discover_supported_files(folder: Path) -> list[Path]:
    """Recursively find supported lecture files inside folder, skipping .notelens/hidden metadata."""
    discovered: list[Path] = []
    if not folder.exists() or not folder.is_dir():
        return discovered

    for root, dirs, files in os.walk(folder):
        dirs[:] = sorted(
            d for d in dirs if d not in SKIP_DIR_NAMES and not d.startswith(".")
        )
        for filename in sorted(files):
            if filename.startswith("~$") or filename.startswith("."):
                continue
            full_path = Path(root) / filename
            if classify_file_type(full_path) is not None:
                discovered.append(full_path)
    return discovered


def normalize_rel_path(path: Path, root: Path) -> str:
    """Return POSIX-style relative path from root to path."""
    return path.resolve().relative_to(root.resolve()).as_posix()


def iter_non_empty_lines(text: str) -> Iterable[str]:
    """Yield stripped lines from text."""
    for line in text.splitlines():
        cleaned = line.strip()
        if cleaned:
            yield cleaned
