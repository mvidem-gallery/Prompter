"""The tracked tree must contain no secrets or personal data."""
import importlib.util
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "check_secrets.py"

_spec = importlib.util.spec_from_file_location("check_secrets", SCRIPT)
cs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cs)

PUB = "8.8" + ".4.4"  # synthetic public address, built at runtime


def kinds(text, path="x.txt"):
    return [k for _, k in cs.scan_text(path, text, [])]


class TreeIsClean(unittest.TestCase):
    def test_scanner_exits_zero(self):
        r = subprocess.run([sys.executable, str(SCRIPT)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


class Patterns(unittest.TestCase):
    def test_documentation_range_not_flagged(self):
        self.assertEqual(kinds("ssh user@203.0.113.7"), [])
        self.assertEqual(kinds("host 203.0.113.7"), [])

    def test_private_and_loopback_not_flagged(self):
        for ip in ("127.0.0.1", "192.168.1.5", "10.0.0.2", "0.0.0.0", "169.254.1.1"):
            self.assertEqual(kinds("addr " + ip), [], ip)

    def test_public_ssh_ip_flagged(self):
        self.assertTrue(kinds("ssh me@" + PUB))

    def test_public_ip_flagged(self):
        self.assertTrue(any("public-ipv4" in k for k in kinds("host " + PUB)))

    def test_version_string_not_flagged(self):
        self.assertEqual(kinds("version 1.2.3.4.5 and v1.2.3"), [])

    def test_home_paths(self):
        self.assertTrue(kinds("C:" + "\\Users\\" + "alice\\code"))
        self.assertTrue(kinds("/" + "home/" + "alice/x"))
        self.assertEqual(kinds("/" + "home/user/x C:" + "\\Users\\" + "username\\x"), [])

    def test_key_shapes(self):
        self.assertTrue(kinds("k=" + "sk-" + "a" * 24))
        self.assertTrue(kinds("k=" + "ghp_" + "A" * 36))
        self.assertTrue(kinds("k=" + "AKIA" + "A" * 16))
        self.assertTrue(kinds("-----BEGIN " + "RSA PRIVATE KEY-----"))

    def test_allowlisted_upstream_key(self):
        key = "AIza" + "A" * 35
        self.assertTrue(kinds(key))
        self.assertEqual(kinds(key, "src/custom_speech_recognition/__init__.py"), [])

    def test_denylist(self):
        hits = [k for _, k in cs.scan_text("a.txt", "my-secret-host", ["secret-host"])]
        self.assertTrue(hits)

    def test_masking(self):
        self.assertNotIn("abcdefghijkl", cs.mask("abcdefghijkl"))


if __name__ == "__main__":
    unittest.main()
