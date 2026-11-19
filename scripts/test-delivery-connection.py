#!/usr/bin/env python3
"""Regression tests for enterprise-connection.praxis export (no Docker)."""
from __future__ import annotations

import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
BOOTSTRAP = ROOT / "scripts" / "delivery-bootstrap.py"


def run_openssl_cert(*, hosts: list[str], days: int = 30, out_dir: pathlib.Path) -> tuple[pathlib.Path, pathlib.Path]:
    cert = out_dir / "cert.pem"
    key = out_dir / "key.pem"
    san_parts = []
    for host in hosts:
        if host.replace(".", "").isdigit() or ":" in host:
            # crude: treat dotted decimal / IPv6-ish as IP; tests use simple IPv4
            try:
                import ipaddress

                ipaddress.ip_address(host)
                san_parts.append(f"IP:{host}")
            except ValueError:
                san_parts.append(f"DNS:{host}")
        else:
            san_parts.append(f"DNS:{host}")
    san = "subjectAltName=" + ",".join(san_parts)
    subprocess.run(
        [
            "openssl",
            "req",
            "-x509",
            "-newkey",
            "rsa:2048",
            "-sha256",
            f"-days={days}",
            "-nodes",
            "-keyout",
            str(key),
            "-out",
            str(cert),
            "-subj",
            "/CN=junstack-admin-test",
            "-addext",
            san,
        ],
        check=True,
        capture_output=True,
    )
    return cert, key


class DeliveryConnectionTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory(prefix="junstack-conn-test-")
        self.root = pathlib.Path(self._tmpdir.name)
        self.config = self.root / "config"
        self.tls = self.config / "tls"
        self.tls.mkdir(parents=True)
        self.scripts = self.root / "scripts"
        self.scripts.mkdir()
        shutil.copy2(BOOTSTRAP, self.scripts / "delivery-bootstrap.py")
        # Minimal stubs so import path ROOT = parents[1] still resolves under self.root
        (self.root / "deploy").mkdir()
        (self.root / "server").mkdir()
        (self.root / "web").mkdir()

    def tearDown(self) -> None:
        self._tmpdir.cleanup()

    def _export(self, host: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
        merged = os.environ.copy()
        if env:
            merged.update(env)
        return subprocess.run(
            [
                sys.executable,
                str(self.scripts / "delivery-bootstrap.py"),
                "--export-connection",
                "--host",
                host,
            ],
            cwd=str(self.root),
            env=merged,
            capture_output=True,
            text=True,
        )

    def test_export_writes_connection_file(self) -> None:
        run_openssl_cert(hosts=["192.168.9.10", "localhost"], out_dir=self.tls)
        proc = self._export("192.168.9.10")
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        path = self.config / "enterprise-connection.praxis"
        self.assertTrue(path.is_file())
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(data["version"], 1)
        self.assertEqual(data["backendUrl"], "https://192.168.9.10")
        self.assertIn("BEGIN CERTIFICATE", data["serverCertificatePem"])
        self.assertEqual(data["serverCertificatePem"].count("BEGIN CERTIFICATE"), 1)

    def test_wrong_host_does_not_overwrite_existing(self) -> None:
        run_openssl_cert(hosts=["192.168.9.10"], out_dir=self.tls)
        first = self._export("192.168.9.10")
        self.assertEqual(first.returncode, 0, first.stderr + first.stdout)
        path = self.config / "enterprise-connection.praxis"
        original = path.read_text(encoding="utf-8")
        bad = self._export("10.0.0.99")
        self.assertNotEqual(bad.returncode, 0)
        self.assertEqual(path.read_text(encoding="utf-8"), original)

    def test_expired_cert_rejected(self) -> None:
        work = self.root / "expired-ca"
        work.mkdir()
        ca_key = work / "ca.key"
        ca_pem = work / "ca.pem"
        key = self.tls / "key.pem"
        req = work / "req.pem"
        cert = self.tls / "cert.pem"
        subprocess.run(
            ["openssl", "genrsa", "-out", str(ca_key), "2048"],
            check=True,
            capture_output=True,
        )
        subprocess.run(
            [
                "openssl",
                "req",
                "-new",
                "-x509",
                "-key",
                str(ca_key),
                "-out",
                str(ca_pem),
                "-days",
                "3650",
                "-subj",
                "/CN=testca",
            ],
            check=True,
            capture_output=True,
        )
        subprocess.run(
            ["openssl", "genrsa", "-out", str(key), "2048"],
            check=True,
            capture_output=True,
        )
        subprocess.run(
            [
                "openssl",
                "req",
                "-new",
                "-key",
                str(key),
                "-out",
                str(req),
                "-subj",
                "/CN=expired-test",
                "-addext",
                "subjectAltName=IP:192.168.9.10",
            ],
            check=True,
            capture_output=True,
        )
        (work / "index.txt").write_text("", encoding="utf-8")
        (work / "serial").write_text("1000\n", encoding="utf-8")
        ca_cnf = work / "ca.cnf"
        ca_cnf.write_text(
            "\n".join(
                [
                    "[ca]",
                    "default_ca=CA_default",
                    "[CA_default]",
                    f"dir={work}",
                    f"database={work / 'index.txt'}",
                    f"serial={work / 'serial'}",
                    f"new_certs_dir={work}",
                    f"certificate={ca_pem}",
                    f"private_key={ca_key}",
                    "default_md=sha256",
                    "policy=policy_any",
                    "[policy_any]",
                    "commonName=supplied",
                    "[v3]",
                    "subjectAltName=IP:192.168.9.10",
                    "extendedKeyUsage=serverAuth",
                ]
            )
            + "\n",
            encoding="utf-8",
        )
        ca_proc = subprocess.run(
            [
                "openssl",
                "ca",
                "-batch",
                "-config",
                str(ca_cnf),
                "-in",
                str(req),
                "-out",
                str(cert),
                "-startdate",
                "20200101000000Z",
                "-enddate",
                "20200102000000Z",
                "-extensions",
                "v3",
            ],
            capture_output=True,
            text=True,
            cwd=str(work),
        )
        if ca_proc.returncode != 0:
            self.fail(f"openssl ca failed: {ca_proc.stderr or ca_proc.stdout}")
        proc = self._export("192.168.9.10")
        self.assertNotEqual(proc.returncode, 0)
        self.assertFalse((self.config / "enterprise-connection.praxis").exists())

    def test_host_format_rejects_scheme_and_port(self) -> None:
        run_openssl_cert(hosts=["192.168.9.10"], out_dir=self.tls)
        for bad in ("https://192.168.9.10", "192.168.9.10:8443", "192.168.9.10/admin"):
            proc = self._export(bad)
            self.assertNotEqual(proc.returncode, 0, bad)

    def test_reuse_existing_tls_pair(self) -> None:
        # Import bootstrap helpers in-process against a temp tree is awkward;
        # instead verify incomplete pair is refused by invoking ensure via export path
        # and a second check: only cert present → export fails; both present → ok.
        run_openssl_cert(hosts=["admin.example.local"], out_dir=self.tls)
        (self.tls / "key.pem").unlink()
        proc = self._export("admin.example.local")
        # export only needs cert.pem; incomplete pair is a start-path concern.
        # Simulate start-path incomplete check by running a tiny snippet.
        snippet = f"""
import importlib.util, pathlib, sys
spec = importlib.util.spec_from_file_location("b", {str(self.scripts / "delivery-bootstrap.py")!r})
mod = importlib.util.module_from_spec(spec)
sys.modules["b"] = mod
spec.loader.exec_module(mod)
mod.TLS_DIR = pathlib.Path({str(self.tls)!r})
mod.TLS_CERT = mod.TLS_DIR / "cert.pem"
mod.TLS_KEY = mod.TLS_DIR / "key.pem"
try:
    mod.ensure_self_signed_tls()
except SystemExit as e:
    print(e)
    raise SystemExit(2)
"""
        check = subprocess.run([sys.executable, "-c", snippet], capture_output=True, text=True)
        self.assertEqual(check.returncode, 2)
        self.assertIn("missing", (check.stdout + check.stderr).lower())

        # Restore key and ensure reuse does not rewrite when both exist.
        run_openssl_cert(hosts=["admin.example.local"], out_dir=self.tls)
        before = (self.tls / "cert.pem").read_bytes()
        snippet2 = f"""
import importlib.util, pathlib, sys
spec = importlib.util.spec_from_file_location("b", {str(self.scripts / "delivery-bootstrap.py")!r})
mod = importlib.util.module_from_spec(spec)
sys.modules["b"] = mod
spec.loader.exec_module(mod)
mod.TLS_DIR = pathlib.Path({str(self.tls)!r})
mod.TLS_CERT = mod.TLS_DIR / "cert.pem"
mod.TLS_KEY = mod.TLS_DIR / "key.pem"
mod.ensure_self_signed_tls()
"""
        ok = subprocess.run([sys.executable, "-c", snippet2], capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stderr + ok.stdout)
        self.assertEqual((self.tls / "cert.pem").read_bytes(), before)
        proc_ok = self._export("admin.example.local")
        self.assertEqual(proc_ok.returncode, 0, proc_ok.stderr + proc_ok.stdout)
        data = json.loads((self.config / "enterprise-connection.praxis").read_text(encoding="utf-8"))
        self.assertEqual(data["backendUrl"], "https://admin.example.local")

    def test_auto_export_only_when_delivery_host_explicit(self) -> None:
        run_openssl_cert(hosts=["192.168.9.10"], out_dir=self.tls)
        snippet = f"""
import importlib.util, os, pathlib, sys
spec = importlib.util.spec_from_file_location("b", {str(self.scripts / "delivery-bootstrap.py")!r})
mod = importlib.util.module_from_spec(spec)
sys.modules["b"] = mod
spec.loader.exec_module(mod)
mod.CONFIG = pathlib.Path({str(self.config)!r})
mod.TLS_DIR = pathlib.Path({str(self.tls)!r})
mod.TLS_CERT = mod.TLS_DIR / "cert.pem"
mod.TLS_KEY = mod.TLS_DIR / "key.pem"
mod.CONNECTION_FILE = mod.CONFIG / "enterprise-connection.praxis"
os.environ.pop("DELIVERY_HOST", None)
mod.maybe_export_connection_after_start()
assert not mod.CONNECTION_FILE.exists(), "guessed path must not write connection file"
os.environ["DELIVERY_HOST"] = "192.168.9.10"
mod.maybe_export_connection_after_start()
assert mod.CONNECTION_FILE.is_file()
"""
        proc = subprocess.run([sys.executable, "-c", snippet], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)


if __name__ == "__main__":
    unittest.main()
