#!/usr/bin/env python3
"""Code to create template README.md files
in each sub-directory.
Usage: python create_readmes-nct.py -h
Edit EXCLUDED_DIRS and EXCLUDED_FILES to suit!
"""

from __future__ import annotations

import argparse
import logging
import sys
from fnmatch import fnmatch
from pathlib import Path

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.INFO)  # DEBUG, INFO, WARNING, ERROR
# ##############################################################

EXCLUDED_DIRS: set[str] = {
    ".git", ".venv", "__pycache__", ".pytest_cache", ".mypy_cache",
    ".ruff_cache", ".tox",
    "node_modules",
    "localpycs",
    "TANSW*",
    "Tasar*",
    "exports",
    "data",
    "dist",
    "build",
    "Junk", "OLD"
} # yapf: disable

EXCLUDED_FILES: set[str] = {
    "*~",  # Emacs backup files
    "#*#",  # Emacs auto-save files
    ".#*",  # Emacs lock/symlink files
    "*.pyc",
    "__*__.py",
}


def should_skip_file(path: Path) -> bool:
    """Return True if a file should be excluded."""
    return any(fnmatch(path.name, pattern) for pattern in EXCLUDED_FILES)


def should_skip(path: Path) -> bool:
    """Return True if a directory should be excluded."""
    return any(fnmatch(path.name, pattern) for pattern in EXCLUDED_DIRS)


def make_readme_content(directory: Path) -> str:
    """Return draft README content for a directory."""
    files = sorted(path for path in directory.iterdir()
                   if (path.is_file() and path.name != "README.md"
                       and not should_skip_file(path)))

    lines: list[str] = [
        f"# {directory.name}",
        "",
        "<!-- DRAFT: Replace or remove this generated content. -->",
        "",
        "## Purpose",
        "",
        f"TODO: Describe the purpose of the `{directory.name}` directory.",
        "",
        "## Contents",
        "",
    ]

    if files:
        for path in files:
            lines.append(f"- `{path.name}` — TODO: describe")

        lines.append("")
    else:
        lines.extend([
            "TODO: Describe what belongs in this directory.",
            "",
        ])

    lines.extend([
        "## Design",
        "",
        "TODO: Explain how the components in this directory fit together.",
        "",
        "## Notes",
        "",
        "TODO: Document important assumptions, constraints, or design decisions.",
        "",
        # "## TODO",
        # "",
        # "- [ ] TODO: Add any outstanding work specific to this directory.",
        # "",
    ])

    return "\n".join(lines)


def make_readme_content_OLD(directory: Path) -> str:
    """Return draft README content for a directory."""
    directories = sorted(path for path in directory.iterdir()
                         if path.is_dir() and not should_skip(path))

    files = sorted(path for path in directory.iterdir()
                   if (path.is_file() and path.name != "README.md"
                       and not should_skip_file(path)))

    lines: list[str] = [
        f"# {directory.name}",
        "",
        "<!-- DRAFT: Replace or remove this generated content. -->",
        "",
        "## Purpose",
        "",
        f"TODO: Describe the purpose of the `{directory.name}` directory.",
        "",
        "## Contents",
        "",
    ]

    if directories:
        lines.extend([
            "### Directories",
            "",
        ])

        for path in directories:
            lines.append(f"- `{path.name}/` — TODO: describe")

        lines.append("")

    if files:
        lines.extend([
            "### Files",
            "",
        ])

        for path in files:
            lines.append(f"- `{path.name}` — TODO: describe")

        lines.append("")

    if not directories and not files:
        lines.extend([
            "TODO: Describe what belongs in this directory.",
            "",
        ])

    lines.extend([
        "## Design",
        "",
        "TODO: Explain how the components in this directory fit together.",
        "",
        "## Important Notes",
        "",
        "TODO: Document important assumptions, constraints, or design decisions.",
        "",
        "## TODO",
        "",
        "- [ ] TODO: Add any outstanding work specific to this directory.",
        "",
    ])

    return "\n".join(lines)


def directory_depth(directory: Path, root: Path) -> int:
    """Return directory depth relative to root."""
    return len(directory.relative_to(root).parts)


def find_directories(root: Path, max_depth: int) -> list[Path]:
    """Find directories below root up to max_depth."""
    directories: list[Path] = []

    for directory in [root, *sorted(root.rglob("*"))]:
        if not directory.is_dir():
            continue

        if should_skip(directory):
            continue

        # Don't descend into excluded directories.
        if any(should_skip(parent) for parent in directory.parents):
            continue

        if directory_depth(directory, root) <= max_depth:
            directories.append(directory)

    logger.debug(f'directories \t= \n{directories}') # yapf: disable
    return directories


def process_directory(directory: Path, execute: bool) -> None:
    """Create a README unless it already exists."""
    readme = directory / "README.md"

    if readme.exists():
        print(f"SKIP   {readme} (already exists)")
        return

    content = make_readme_content(directory)

    if not execute:
        print()
        print("=" * 80)
        print(f"WOULD CREATE: {readme}")
        print("=" * 80)
        print(content)
        return

    # Recheck immediately before writing so an existing README
    # can never be overwritten.
    if readme.exists():
        print(f"SKIP   {readme} (already exists)")
        return

    readme.write_text(content, encoding="utf-8")
    print(f"CREATE {readme}")


def main() -> None:
    """Run the README generator."""
    parser = argparse.ArgumentParser(
        description="Create draft README.md files throughout a project.")

    parser.add_argument(
        "root",
        nargs="?",
        type=Path,
        default=Path("."),
        help="Project root directory (default: current directory).",
    )

    parser.add_argument(
        "--depth",
        type=int,
        default=2,
        help="Maximum directory depth to process (default: 2).",
    )

    parser.add_argument(
        "--execute",
        action="store_true",
        help=("Actually create README.md files. Without this option, "
              "only show what would be created."),
    )

    args = parser.parse_args()

    if args.depth < 0:
        parser.error("--depth must be >= 0")

    root = args.root.resolve()

    if not root.is_dir():
        parser.error(f"Not a directory: {root}")

    directories = find_directories(root, args.depth)

    if args.execute:
        print(f"Creating draft READMEs under: {root}")
    else:
        print("DRY RUN: no files will be created.")
        print("Use --execute to create files.")

    print(f"Maximum depth: {args.depth}")

    for directory in directories:
        process_directory(directory, args.execute)


if __name__ == "__main__":
    main()
