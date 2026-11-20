import fnmatch
import os
import re
import shutil
import subprocess
import sys
import yaml

BASE_OWNERSHIP = {
    "architect-bot@trio.local": [".agents/architect/**"],
    "architect-ops-bot@trio.local": [".agents/architect-ops/**", ".agents/infra/**", ".agents/tests/e2e/**", ".env.example", ".github/**"],
    "backend-bot@trio.local": [".agents/backend/**", ".agents/contracts/openapi.yaml"],
    "frontend-bot@trio.local": [".agents/frontend/**", ".agents/tests/contract/frontend/**"],
    "codegen-bot@trio.local": [".agents/packages/api-client/**", ".agents/contracts/CHANGELOG.md", ".agents/digests/**"],
}

BOT_SIGNERS = set(BASE_OWNERSHIP.keys())

ALWAYS_BIG_TOKEN_RE = re.compile(
    r"(?:^|[/_.-])(migrations?|auth[nz]?|authentication|authorization|security|guards?)(?:$|[/_.-])",
    re.IGNORECASE,
)

ALWAYS_BIG_MANIFEST_BASENAMES = [
    "package.json",
    "package-lock.json",
    "pnpm-lock.yaml",
    "yarn.lock",
    "pyproject.toml",
    "requirements*.txt",
    "poetry.lock",
    "uv.lock",
    "go.mod",
    "go.sum",
    "cargo.toml",
    "cargo.lock",
]

RUNTIME_EXTS = (".py", ".ts", ".tsx", ".js", ".jsx", ".go", ".rs", ".java", ".cs", ".rb", ".php")
CLASSIFY_EXEMPT_BOT_SIGNERS = {
    "architect-bot@trio.local",
    "codegen-bot@trio.local",
}
BACKPRESSURE_SIGNER_TO_ROLE = {
    "backend-bot@trio.local": "backend",
    "frontend-bot@trio.local": "frontend",
}


def is_human_signer(signer):
    """Any valid signer in .github/allowed_signers that is not a bot principal is a registered human key."""
    return bool(signer) and signer not in BOT_SIGNERS


def is_classify_exempt(signers):
    return all(is_human_signer(s) or s in CLASSIFY_EXEMPT_BOT_SIGNERS for s in signers)


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, check=True).stdout.strip()


def load_yaml(path, default):
    if not os.path.exists(path):
        return default
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or default


def write_github_output(key, value):
    gh_out = os.environ.get("GITHUB_OUTPUT")
    if gh_out:
        with open(gh_out, "a", encoding="utf-8") as f:
            f.write(f"{key}={value}\n")


def is_test_file(fpath):
    norm = fpath.replace("\\", "/").lower()
    parts = norm.split("/")
    base = parts[-1]
    if any(p in ("tests", "test", "__tests__", "e2e") for p in parts[:-1]):
        return True
    return (
        base.startswith("test_")
        or ".test." in base
        or ".spec." in base
        or base.endswith(("_test.py", "_test.go", "_test.rs"))
    )


def is_sensitive_path(fpath, extra_patterns, contract_path=".agents/contracts/openapi.yaml"):
    low = fpath.replace("\\", "/").lower()
    base = os.path.basename(low)
    if low == contract_path.replace("\\", "/").lower():
        return True
    if any(fnmatch.fnmatch(base, pat.lower()) for pat in ALWAYS_BIG_MANIFEST_BASENAMES):
        return True
    if ALWAYS_BIG_TOKEN_RE.search(low):
        return True
    return any(fnmatch.fnmatch(low, pat.lower()) for pat in extra_patterns)


def verify_commits_and_ownership(base_ref, cfg):
    shas = run(["git", "rev-list", f"{base_ref}..HEAD"]).splitlines()
    if not shas:
        print("No commits to verify.")
        return set()

    signers = set()
    ownership_cfg = cfg.get("ownership", {})
    contract_path = (cfg.get("contract_path") or ".agents/contracts/openapi.yaml").replace("\\", "/")
    ssh_keygen = shutil.which("ssh-keygen")
    for sha in shas:
        git_cmd = ["git", "-c", "gpg.ssh.allowedSignersFile=.github/allowed_signers"]
        if ssh_keygen:
            git_cmd.extend(["-c", f"gpg.ssh.program={ssh_keygen}"])
        git_cmd.extend(["log", "-1", "--format=%G?|%GS", sha])
        sig_info = run(git_cmd)
        status, signer = (sig_info.split("|", 1) + [""])[:2]
        if status != "G":
            sys.exit(f"FAIL: Commit {sha} lacks a valid SSH signature in .github/allowed_signers (status={status}).")

        signers.add(signer)
        if is_human_signer(signer):
            continue

        role_prefix = signer.split("-bot@", 1)[0].replace("-", "_")
        allowed = list(BASE_OWNERSHIP.get(signer, [])) + list(ownership_cfg.get(role_prefix, []))
        if signer == "backend-bot@trio.local":
            allowed.append(contract_path)
        changed_files = run(["git", "diff-tree", "--no-commit-id", "--name-only", "-r", sha]).splitlines()

        for fpath in changed_files:
            low = fpath.replace("\\", "/").lower()
            if low == ".github/allowed_signers" or low.startswith((".antigravity/", ".gemini/")):
                sys.exit(f"FAIL: Bot '{signer}' modified protected path '{fpath}' in {sha}.")
            if not any(fnmatch.fnmatch(fpath, pat) for pat in allowed):
                sys.exit(f"FAIL: Bot '{signer}' is not allowed to modify '{fpath}' in {sha}.")

    return signers


def compute_patch_id(base_ref):
    diff_proc = subprocess.Popen(
        ["git", "diff", f"{base_ref}...HEAD", "--", ".", ":!.agents/contracts/CHANGELOG.md", ":!.agents/packages/api-client/*"],
        stdout=subprocess.PIPE, text=True
    )
    pid_proc = subprocess.Popen(
        ["git", "patch-id", "--stable"],
        stdin=diff_proc.stdout, stdout=subprocess.PIPE, text=True
    )
    diff_proc.stdout.close()
    out, _ = pid_proc.communicate()
    return out.strip().split()[0] if out.strip() else ""


def check_unreviewed_backpressure(cfg, signers, reviews):
    if not signers or is_classify_exempt(signers):
        return

    classify_cfg = cfg.get("classify", {})
    max_unreviewed = int(classify_cfg.get("max_unreviewed", 3))
    reviewed_ids = {
        (r.get("change_id") or r.get("id"))
        for r in reviews
        if r.get("verdict") and (r.get("change_id") or r.get("id"))
    }

    for signer in sorted(signers):
        role = BACKPRESSURE_SIGNER_TO_ROLE.get(signer)
        if not role:
            continue
        changes = load_yaml(f".agents/{role}/changes.yaml", {}).get("changes", []) or []
        unreviewed = [
            ch.get("id", "unknown")
            for ch in changes
            if ch.get("status") not in ("reverted", "abandoned", "closed")
            and ch.get("id") not in reviewed_ids
        ]
        if len(unreviewed) > max_unreviewed:
            sys.exit(
                f"FAIL: Review backpressure exceeded for '{role}': {len(unreviewed)} unreviewed active "
                f"changes (max {max_unreviewed}): {unreviewed}. Wait for Architect review (AWAITING_REVIEW)."
            )
        print(f"PASS: Review backpressure OK for '{role}' ({len(unreviewed)}/{max_unreviewed} unreviewed).")


def check_classification_and_big_gate(base_ref, cfg, signers):
    if not signers or is_classify_exempt(signers):
        print(f"PASS: Classification gate bypassed for exempt signers: {sorted(signers)}.")
        write_github_output("is_big", "false")
        return False

    classify_cfg = cfg.get("classify", {})
    max_lines = int(classify_cfg.get("max_net_lines", 250))
    max_files = int(classify_cfg.get("max_files", 8))
    extra_sensitive = classify_cfg.get("sensitive_paths", [])
    contract_path = (cfg.get("contract_path") or ".agents/contracts/openapi.yaml").replace("\\", "/")

    changed_files = [f for f in run(["git", "diff", "--name-only", f"{base_ref}...HEAD"]).splitlines() if f]
    numstat = run(["git", "diff", "--numstat", f"{base_ref}...HEAD"]).splitlines()
    # Count total changed lines (added + deleted) so large equal-size rewrites cannot bypass the gate
    changed_lines = 0
    for line in numstat:
        parts = line.split("\t")
        if len(parts) >= 2 and parts[0].isdigit() and parts[1].isdigit():
            changed_lines += int(parts[0]) + int(parts[1])

    is_big = (
        len(changed_files) > max_files
        or changed_lines > max_lines
        or any(is_sensitive_path(f, extra_sensitive, contract_path) for f in changed_files)
    )

    # Check if manifest registers this branch as Big or Medium
    branch = os.environ.get("GITHUB_HEAD_REF") or run(["git", "rev-parse", "--abbrev-ref", "HEAD"])
    declared_class = None
    declared_change_id = None
    for role in ("backend", "frontend", "architect-ops"):
        data = load_yaml(f".agents/{role}/changes.yaml", {})
        for ch in data.get("changes", []) or []:
            if ch.get("branch") == branch and ch.get("status") == "active":
                declared_class = ch.get("class")
                declared_change_id = ch.get("id")
                if declared_class == "big":
                    is_big = True

    runtime_files = [f for f in changed_files if f.endswith(RUNTIME_EXTS) and not is_test_file(f)]
    if declared_class is None and runtime_files:
        print(f"Auto-promoting unregistered runtime change (Trivial touching runtime code: {runtime_files}) to Big.")
        is_big = True

    reviews = load_yaml(".agents/architect/reviews.yaml", {}).get("reviews", []) or []
    check_unreviewed_backpressure(cfg, signers, reviews)

    if is_big:
        patch_id = compute_patch_id(base_ref)
        if not patch_id:
            sys.exit("FAIL: Could not compute non-empty patch_id for Big change.")
        matched = False
        for r in reviews:
            if r.get("verdict") != "reviewed-ok" or r.get("patch_id") != patch_id:
                continue
            review_cid = r.get("change_id") or r.get("id")
            if declared_change_id and review_cid and review_cid != declared_change_id:
                continue
            matched = True
            break
        if not matched:
            cid_note = f" for change_id '{declared_change_id}'" if declared_change_id else ""
            sys.exit(
                f"FAIL: Change is classified/auto-promoted as Big, but no 'reviewed-ok' verdict in "
                f".agents/architect/reviews.yaml matches patch_id '{patch_id}'{cid_note}."
            )
        print(f"PASS: Big-change gate satisfied (patch_id={patch_id}).")
    else:
        print("PASS: Classification gate satisfied (non-Big).")

    write_github_output("is_big", "true" if is_big else "false")
    return is_big


def main():
    base_ref = os.environ.get("TRIO_BASE_REF", "origin/main")
    cfg = load_yaml(".antigravity/trio.yaml", {})
    signers = verify_commits_and_ownership(base_ref, cfg)
    check_classification_and_big_gate(base_ref, cfg, signers)


if __name__ == "__main__":
    main()
