"""Unified test and syntax check runner for Prompter.

Discovers and runs Python syntax checks (py_compile), frontend TypeScript/Vite
build checks (when src/frontend/package.json exists), and unittest suites under
tests/backend, tests/frontend, and (when present) tests/e2e.
"""

from __future__ import annotations

import argparse
import os
import py_compile
import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

EXCLUDED_DIRS = {
    ".agents",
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
    src_dir = root / "src"
    pythonpath_entries = [str(root), str(src_dir)] if src_dir.is_dir() else [str(root)]
    existing_pp = env.get("PYTHONPATH", "")
    if existing_pp:
        pythonpath_entries.append(existing_pp)
    env["PYTHONPATH"] = os.pathsep.join(pythonpath_entries)

    proc = subprocess.run(cmd, cwd=root, env=env)
    if proc.returncode != 0:
        return "FAIL", f"{name} suite exited with code {proc.returncode}."
    return "PASS", f"Executed {len(test_files)} test file(s)."


def run_frontend_build(
    root: Path,
    verbose: bool = False,
    fail_on_missing: bool = False,
) -> tuple[str, str]:
    """Run TypeScript typecheck and Vite production build when src/frontend/package.json exists."""
    frontend_dir = root / "src" / "frontend"
    pkg_json = frontend_dir / "package.json"
    if not pkg_json.is_file():
        status = "FAIL" if fail_on_missing else "SKIP"
        return status, "src/frontend/package.json not found."

    npm_exe = shutil.which("npm")
    if npm_exe is None:
        status = "FAIL" if fail_on_missing else "SKIP"
        return status, "npm executable not found in PATH."

    if not (frontend_dir / "node_modules").is_dir():
        install_cmd = (
            [npm_exe, "ci"]
            if (frontend_dir / "package-lock.json").is_file()
            else [npm_exe, "install"]
        )
        install_proc = subprocess.run(
            install_cmd,
            cwd=frontend_dir,
            capture_output=not verbose,
            text=True,
        )
        if install_proc.returncode != 0:
            if not verbose and install_proc.stderr:
                print(install_proc.stderr, file=sys.stderr)
            return "FAIL", f"Frontend dependency install exited with code {install_proc.returncode}."

    build_proc = subprocess.run(
        [npm_exe, "run", "build"],
        cwd=frontend_dir,
        capture_output=not verbose,
        text=True,
    )
    if build_proc.returncode != 0:
        if not verbose and build_proc.stdout:
            print(build_proc.stdout)
        if not verbose and build_proc.stderr:
            print(build_proc.stderr, file=sys.stderr)
        return "FAIL", f"Frontend build exited with code {build_proc.returncode}."

    dist_index = frontend_dir / "dist" / "index.html"
    if not dist_index.is_file():
        return "FAIL", "Frontend build completed without producing src/frontend/dist/index.html."
    return "PASS", "Built frontend TypeScript/Vite bundle (src/frontend/dist/index.html)."


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments for the unified test runner."""
    parser = argparse.ArgumentParser(
        description="Run Prompter syntax checks, frontend build, and unittest suites."
    )
    parser.add_argument(
        "-s",
        "--suite",
        choices=["all", "syntax", "backend", "frontend-build", "frontend", "e2e"],
        default="all",
        help="Suite to run (default: all -> syntax, backend, frontend-build, frontend, plus e2e if present).",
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
        selected = ["syntax", "backend"]
        if (REPO_ROOT / "src" / "frontend" / "package.json").is_file():
            selected.append("frontend-build")
        selected.append("frontend")
        if (REPO_ROOT / resolve_e2e_dir(REPO_ROOT)).is_dir():
            selected.append("e2e")
    else:
        selected = [args.suite]

    results: list[tuple[str, str, str]] = []
    for target in selected:
        print(f"\n==> Running {target}...")
        if target == "syntax":
            status, detail = run_syntax_checks(REPO_ROOT, verbose=args.verbose)
        elif target == "frontend-build":
            status, detail = run_frontend_build(
                REPO_ROOT,
                verbose=args.verbose,
                fail_on_missing=args.fail_on_missing,
            )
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
