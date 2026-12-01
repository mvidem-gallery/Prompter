"""Scan the repository for secrets and personal data (stdlib only).

Usage:
    python scripts/check_secrets.py            # scan tracked files
    python scripts/check_secrets.py --history  # scan every blob in all history

Optional git-ignored ``.secrets-denylist`` at the repo root: exact strings,
one per line, ``#`` comments. Any occurrence fails the scan.
Output: ``path:line: kind``. Matched secrets are masked. Exit 1 on findings.
"""
import argparse
import ipaddress
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

SSH_IP = re.compile(r"\b[\w.-]+@\d{1,3}(?:\.\d{1,3}){3}\b")
IPV4 = re.compile(r"(?<![\w.])\d{1,3}(?:\.\d{1,3}){3}(?![\w]|\.\d)")
WIN_HOME = re.compile(r"[A-Za-z]:\\\\?Users\\\\?[^\\/\s\"']+")
POSIX_HOME = re.compile(r"(?<![\w.])/(?:home|Users)/([^/\s\"'`:]+)")
GENERIC_NAMES = {"user", "username", "you", "<name>", "<user>", "path", "example",
                 "name", "yourname", "your-name", "public", "default", "all users",
                 "%username%", "$user", "${user}", "~"}
KEY_PATTERNS = [
    ("openai-key", re.compile(r"sk-[A-Za-z0-9_-]{20,}")),
    ("anthropic-key", re.compile(r"sk-ant-[A-Za-z0-9_-]{20,}")),
    ("github-token", re.compile(r"gh[pousr]_[A-Za-z0-9]{30,}")),
    ("aws-access-key", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("google-api-key", re.compile(r"AIza[0-9A-Za-z_-]{35}")),
    ("private-key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
]
# (file, kind): known public values, allowed by location and pattern only.
ALLOWLIST = {
    ("src/custom_speech_recognition/__init__.py", "google-api-key"),
}
NO_IP_SUFFIXES = (".lock",)
NO_IP_NAMES = {"package-lock.json"}
DOC_NETS = [ipaddress.ip_network(n) for n in
            ("192.0.2.0/24", "198.51.100.0/24", "203.0.113.0/24")]


def mask(s):
    if len(s) <= 6:
        return "*" * len(s)
    return s[:2] + "*" * min(len(s) - 4, 8) + s[-2:]


def public_ip(text):
    try:
        ip = ipaddress.ip_address(text)
    except ValueError:
        return False
    if (ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_unspecified
            or ip.is_multicast or ip.is_reserved):
        return False
    return not any(ip in n for n in DOC_NETS)


def load_denylist():
    p = ROOT / ".secrets-denylist"
    if not p.is_file():
        return []
    out = []
    for line in p.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            out.append(line)
    return out


def is_binary(data):
    return b"\0" in data[:8192]


def scan_text(path, text, denylist):
    """Yield (line_no, kind) findings for one file's text."""
    path = path.replace("\\", "/")
    name = path.rsplit("/", 1)[-1]
    check_ip = not (name in NO_IP_NAMES or name.endswith(NO_IP_SUFFIXES))
    for no, line in enumerate(text.splitlines(), 1):
        for m in SSH_IP.finditer(line):
            ip = m.group().split("@", 1)[1]
            if public_ip(ip):
                yield no, f"ssh-user-at-ip ({mask(m.group())})"
        if check_ip:
            for m in IPV4.finditer(line):
                if public_ip(m.group()):
                    yield no, f"public-ipv4 ({mask(m.group())})"
        for m in WIN_HOME.finditer(line):
            user = re.split(r"\\+", m.group())[-1]
            if user.lower() not in GENERIC_NAMES:
                yield no, f"windows-home-path ({mask(m.group())})"
        for m in POSIX_HOME.finditer(line):
            if m.group(1).lower() not in GENERIC_NAMES:
                yield no, f"posix-home-path ({mask(m.group())})"
        for kind, rx in KEY_PATTERNS:
            for m in rx.finditer(line):
                if (path, kind) in ALLOWLIST:
                    continue
                yield no, f"{kind} ({mask(m.group())})"
        for d in denylist:
            if d in line:
                yield no, f"denylist ({mask(d)})"


def git(*args, input=None):
    return subprocess.run(["git", "-C", str(ROOT), *args], input=input,
                          capture_output=True, check=True).stdout


def scan_tree(denylist):
    findings = []
    files = git("ls-files", "-z").decode("utf-8", "replace").split("\0")
    for rel in filter(None, files):
        p = ROOT / rel
        if not p.is_file():
            continue
        data = p.read_bytes()
        if is_binary(data):
            continue
        for no, kind in scan_text(rel, data.decode("utf-8", "replace"), denylist):
            findings.append(f"{rel}:{no}: {kind}")
    return findings


def scan_history(denylist):
    findings = []
    listing = git("rev-list", "--objects", "--all").decode("utf-8", "replace")
    paths = {}
    for line in listing.splitlines():
        sha, _, path = line.partition(" ")
        paths.setdefault(sha, path)
    # commit that introduced each blob (best effort)
    commit_of = {}
    log = git("log", "--all", "--raw", "--no-abbrev", "--no-renames",
              "--format=%x01%h").decode("utf-8", "replace")
    cur = None
    for line in log.splitlines():
        if line.startswith("\x01"):
            cur = line[1:]
        elif line.startswith(":") and cur:
            parts = line.split()
            if len(parts) >= 4:
                commit_of[parts[3]] = cur
    shas = list(paths)
    types = git("cat-file", "--batch-check",
                input=("\n".join(shas) + "\n").encode()).decode().splitlines()
    blobs = [s for s, t in zip(shas, types) if t.split()[1:2] == ["blob"]]
    out = subprocess.run(["git", "-C", str(ROOT), "cat-file", "--batch"],
                         input=("\n".join(blobs) + "\n").encode(),
                         capture_output=True, check=True).stdout
    pos = 0
    for sha in blobs:
        nl = out.index(b"\n", pos)
        size = int(out[pos:nl].split()[2])
        data = out[nl + 1:nl + 1 + size]
        pos = nl + 1 + size + 1
        if is_binary(data):
            continue
        path = paths[sha] or sha[:10]
        where = f"{path} @ {commit_of.get(sha, sha[:10])}"
        for no, kind in scan_text(path, data.decode("utf-8", "replace"), denylist):
            findings.append(f"{where}:{no}: {kind}")
    return findings


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--history", action="store_true",
                    help="scan every blob reachable from --all")
    args = ap.parse_args(argv)
    denylist = load_denylist()
    findings = scan_history(denylist) if args.history else scan_tree(denylist)
    for f in findings:
        print(f)
    if findings:
        print(f"{len(findings)} finding(s)", file=sys.stderr)
        return 1
    print("clean")
    return 0


if __name__ == "__main__":
    sys.exit(main())
