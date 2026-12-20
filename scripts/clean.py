# Delete generated cache files from the project. Safe to run at any time.

import argparse
import os
import shutil
from pathlib import Path

# The project root is one folder above scripts/.
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Folders that tools create and re-create on their own.
CACHE_DIRS = {"__pycache__", ".pytest_cache", ".ruff_cache", ".mypy_cache"}

# Files that Python creates and re-creates on its own.
CACHE_FILE_ENDINGS = (".pyc", ".pyo")

# Never look inside these folders.
SKIP_DIRS = {".venv", ".git", "node_modules"}


def find_targets(root: Path) -> list[Path]:
    """Every cache folder and cache file under `root`, skipping protected folders."""
    targets: list[Path] = []
    for folder, subfolders, files in os.walk(root):
        # Decide which subfolders to enter. Removing a name from `subfolders`
        # tells os.walk not to go inside it.
        for name in list(subfolders):
            if name in SKIP_DIRS:
                subfolders.remove(name)                # protected: don't even look
            elif name in CACHE_DIRS:
                targets.append(Path(folder, name))     # delete the whole folder
                subfolders.remove(name)                # no need to look inside
        for name in files:
            if name.endswith(CACHE_FILE_ENDINGS):
                targets.append(Path(folder, name))
    return targets


def main() -> None:
    parser = argparse.ArgumentParser(description="Delete generated cache files.")
    parser.add_argument("--dry-run", action="store_true",
                        help="only show what would be deleted")
    args = parser.parse_args()

    targets = find_targets(PROJECT_ROOT)
    if not targets:
        print("Nothing to clean.")
        return

    for path in targets:
        action = "would delete" if args.dry_run else "deleting"
        print(f"{action}  {path.relative_to(PROJECT_ROOT)}")
        if not args.dry_run:
            if path.is_dir():
                shutil.rmtree(path)    # a folder and everything in it
            else:
                path.unlink()          # a single file

    verb = "found" if args.dry_run else "removed"
    print(f"{len(targets)} item(s) {verb}.")


if __name__ == "__main__":
    main()