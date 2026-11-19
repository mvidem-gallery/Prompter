"""Unified test and syntax check runner for Ecoute.

Discovers and runs Python syntax checks (py_compile) as well as unittest
suites under tests/backend, tests/frontend, and (when present) tests/e2e.
"""

from __future__ import annotations

import argparse
import os
import py_compile
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

EXCLUDED_DIRS = {
    ".git",
    ".pytest_cache",
    ".venv",
    ".worktrees",
    "__pycache__",
    "build",
    "dist",
    "node_modules",
    "venv",
}

DEFAULT_SUITES = ("syntax", "backend", "frontend")

TEST_SUITE_DIRS: dict[str, Path] = {
    "backend": Path("tests/backend"),
    "frontend": Path("tests/frontend"),
    "e2e": Path("tests/e2e"),
}

E2E_FALLBACK_DIR = Path(".agents/tests/e2e")


def resolve_e2e_dir(root: Path) -> Path:
    """Return tests/e2e if present, otherwise fall back to .agents/tests/e2e."""
    primary = TEST_SUITE_DIRS["e2e"]
    if (root / primary).is_dir():
        return primary
    if (root / E2E_FALLBACK_DIR).is_dir():
        return E2E_FALLBACK_DIR
    return primary


def discover_python_files(root: Path) -> list[Path]:
    """Return sorted Python source files under root, skipping ignored dirs."""
    py_files: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in EXCLUDED_DIRS)
        for fname in sorted(filenames):
            if fname.endswith(".py"):
                py_files.append(Path(dirpath) / fname)
    return py_files


def run_syntax_checks(root: Path, verbose: bool = False) -> tuple[str, str]:
    """Compile all discovered Python files with py_compile."""
    files = discover_python_files(root)
    if not files:
        return "SKIP", "No Python files found."

    failures: list[str] = []
    for path in files:
        rel = path.relative_to(root)
        try:
            py_compile.compile(str(path), doraise=True)
            if verbose:
                print(f"  [ok] {rel}")
        except py_compile.PyCompileError as exc:
            failures.append(f"{rel}: {exc.msg}")
            print(f"  [FAIL] {rel}: {exc.msg}", file=sys.stderr)

    if failures:
        return "FAIL", f"{len(failures)}/{len(files)} file(s) failed syntax check."
    return "PASS", f"Compiled {len(files)} Python file(s)."


def run_unittest_suite(
    name: str,
    suite_rel: Path,
    root: Path,
    verbose: bool = False,
    fail_on_missing: bool = False,
) -> tuple[str, str]:
    """Discover and execute unittest cases in a suite directory."""
    suite_dir = root / suite_rel
    if not suite_dir.is_dir():
        status = "FAIL" if fail_on_missing else "SKIP"
        return status, f"{suite_rel.as_posix()} not found."

    test_files = sorted(suite_dir.rglob("test_*.py"))
    if not test_files:
        status = "FAIL" if fail_on_missing else "SKIP"
        return status, f"No test_*.py files in {suite_rel.as_posix()}."

    top_dir = suite_dir if suite_rel.parts[0].startswith(".") else root
    cmd = [
        sys.executable,
        "-m",
        "unittest",
        "discover",
        "-s",
        str(suite_dir),
        "-t",
        str(top_dir),
        "-p",
        "test_*.py",
    ]
    if verbose:
        cmd.append("-v")

    env = os.environ.copy()
    existing_pp = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = (
        f"{root}{os.pathsep}{existing_pp}" if existing_pp else str(root)
    )

    proc = subprocess.run(cmd, cwd=root, env=env)
    if proc.returncode != 0:
        return "FAIL", f"{name} suite exited with code {proc.returncode}."
    return "PASS", f"Executed {len(test_files)} test file(s)."


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments for the unified test runner."""
    parser = argparse.ArgumentParser(
        description="Run Ecoute syntax checks and unittest suites."
    )
    parser.add_argument(
        "-s",
        "--suite",
        choices=["all", "syntax", "backend", "frontend", "e2e"],
        default="all",
        help="Suite to run (default: all -> syntax, backend, frontend, plus e2e if present).",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Enable verbose output for syntax checks and unittest.",
    )
    parser.add_argument(
        "--fail-on-missing",
        action="store_true",
        help="Treat missing or empty test suite directories as failures instead of skips.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Entrypoint for scripts/run_tests.py."""
    args = parse_args(argv)

    if args.suite == "all":
        selected = list(DEFAULT_SUITES)
        if (REPO_ROOT / resolve_e2e_dir(REPO_ROOT)).is_dir():
            selected.append("e2e")
    else:
        selected = [args.suite]

    results: list[tuple[str, str, str]] = []
    for target in selected:
        print(f"\n==> Running {target}...")
        if target == "syntax":
            status, detail = run_syntax_checks(REPO_ROOT, verbose=args.verbose)
        else:
            suite_rel = resolve_e2e_dir(REPO_ROOT) if target == "e2e" else TEST_SUITE_DIRS[target]
            status, detail = run_unittest_suite(
                target,
                suite_rel,
                REPO_ROOT,
                verbose=args.verbose,
                fail_on_missing=args.fail_on_missing,
            )
        results.append((target, status, detail))

    print("\n=== Test Summary ===")
    has_failure = False
    for target, status, detail in results:
        print(f"  [{status}] {target}: {detail}")
        if status == "FAIL":
            has_failure = True

    return 1 if has_failure else 0


if __name__ == "__main__":
    raise SystemExit(main())
