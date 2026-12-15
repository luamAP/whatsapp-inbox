"""Testes do script de pré-voo somente leitura scripts/preflight_vm.sh."""

import json
import os
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT_PATH = REPO_ROOT / "scripts" / "preflight_vm.sh"


def _write_executable(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8")
    current_mode = path.stat().st_mode
    path.chmod(current_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def _create_standard_stubs(
    stub_dir: Path,
    *,
    docker_info_fail: bool = False,
    container_apikey: str = "secret-test-key-999",
    curl_marker: Path | None = None,
) -> None:
    """Cria stubs determinísticos para docker, curl, df, ss, nc e openssl."""
    docker_info_block = (
        'if [ "${1:-}" = "info" ]; then\n'
        + ('  echo "Cannot connect to the Docker daemon" >&2\n  exit 1\n' if docker_info_fail else '  echo "Server Version: 24.0.0"\n  exit 0\n')
        + "fi\n"
    )

    docker_stub = f"""#!/usr/bin/env bash
set -u
{docker_info_block}
if [ "${{1:-}}" = "network" ] && [ "${{2:-}}" = "ls" ]; then
  echo "NETWORK ID     NAME                   DRIVER    SCOPE"
  echo "abc123456789   evolutionapi_default   bridge    local"
  exit 0
fi
if [ "${{1:-}}" = "inspect" ]; then
  args="$*"
  if printf '%s' "$args" | grep -q "NetworkSettings.Networks"; then
    echo '{{"evolutionapi_default":{{"IPAddress":"172.18.0.2","Aliases":["evolution_api"]}}}}'
    exit 0
  fi
  if printf '%s' "$args" | grep -q "Config.Env"; then
    echo "AUTHENTICATION_API_KEY={container_apikey}"
    echo "AUTHENTICATION_EXPOSE_IN_FETCH_INSTANCES=true"
    echo "WEBHOOK_GLOBAL_TOKEN=tok-123"
    echo "DB_PASSWORD=pw-abc"
    exit 0
  fi
  echo "[]"
  exit 0
fi
if [ "${{1:-}}" = "system" ] && [ "${{2:-}}" = "df" ]; then
  echo "TYPE            TOTAL     ACTIVE    SIZE      RECLAIMABLE"
  echo "Images          5         3         2.1GB     500MB"
  exit 0
fi
exit 0
"""
    _write_executable(stub_dir / "docker", docker_stub)

    marker_line = f'echo "$*" >> "{curl_marker}"\n' if curl_marker is not None else ""
    curl_stub = f"""#!/usr/bin/env bash
set -u
{marker_line}cat <<'JSON'
{{"enabled":true,"url":"https://inbox.example.local/webhook","webhookByEvents":false,"webhookBase64":false,"events":["MESSAGES_UPSERT","GROUPS_UPDATE"],"apikey":"inst-tok-456","headers":{{"authorization":"Bearer xyz"}}}}
JSON
exit 0
"""
    _write_executable(stub_dir / "curl", curl_stub)

    df_stub = """#!/usr/bin/env bash
set -u
echo "Filesystem      Size  Used Avail Use% Mounted on"
echo "/dev/vda1        40G   31G  6.9G  82% /"
exit 0
"""
    _write_executable(stub_dir / "df", df_stub)

    ss_stub = """#!/usr/bin/env bash
set -u
echo "Netid State  Recv-Q Send-Q Local Address:Port Peer Address:Port Process"
echo "tcp   LISTEN 0      511    0.0.0.0:80         0.0.0.0:*"
echo "tcp   LISTEN 0      128    0.0.0.0:5432       0.0.0.0:*"
exit 0
"""
    _write_executable(stub_dir / "ss", ss_stub)

    nc_stub = """#!/usr/bin/env bash
set -u
echo "Connection to zimbra.example.local 587 port [tcp/submission] succeeded!" >&2
exit 0
"""
    _write_executable(stub_dir / "nc", nc_stub)

    openssl_stub = """#!/usr/bin/env bash
set -u
echo "CONNECTED(00000003)"
echo "250 STARTTLS"
echo "Verify return code: 0 (ok)"
exit 0
"""
    _write_executable(stub_dir / "openssl", openssl_stub)


def _base_env(stub_dir: Path, extra: dict[str, str] | None = None) -> dict[str, str]:
    env = {
        "PATH": f"{stub_dir}:{os.environ.get('PATH', '/usr/bin:/bin')}",
        "HOME": str(stub_dir),
    }
    if extra:
        env.update(extra)
    return env


class TestPreflightScript(unittest.TestCase):
    """Validações de sintaxe, CLI, saída, sanitização e degradação graciosa."""

    def test_syntax_and_executable_permission(self) -> None:
        self.assertTrue(SCRIPT_PATH.is_file(), f"Script não encontrado: {SCRIPT_PATH}")
        self.assertTrue(
            os.access(SCRIPT_PATH, os.X_OK),
            f"Script sem permissão de execução (+x): {SCRIPT_PATH}",
        )
        proc = subprocess.run(
            ["bash", "-n", str(SCRIPT_PATH)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, f"bash -n falhou: {proc.stderr}")

    def test_help_and_invalid_cli_arguments(self) -> None:
        for flag in ("--help", "-h"):
            with self.subTest(flag=flag):
                proc = subprocess.run(
                    [str(SCRIPT_PATH), flag],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertIn("--format", proc.stdout)
                self.assertIn("EVOLUTION_CONTAINER", proc.stdout)
                self.assertIn("EVOLUTION_URL", proc.stdout)
                self.assertIn("EVOLUTION_API_KEY", proc.stdout)
                self.assertIn("ZIMBRA_HOST", proc.stdout)

        for bad_args in (["--format", "invalid"], ["--flag-desconhecida"]):
            with self.subTest(bad_args=bad_args):
                proc = subprocess.run(
                    [str(SCRIPT_PATH), *bad_args],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(proc.returncode, 2, f"stdout={proc.stdout} stderr={proc.stderr}")
                self.assertTrue(proc.stderr.strip(), "Erro esperado em stderr")

    def test_full_execution_text_and_json_modes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            stub_dir = Path(tmp)
            _create_standard_stubs(stub_dir)
            env = _base_env(
                stub_dir,
                {
                    "EVOLUTION_CONTAINER": "evolution_api",
                    "EVOLUTION_URL": "http://127.0.0.1:8080",
                    "EVOLUTION_API_KEY": "secret-test-key-999",
                    "INSTANCE_NAME": "suporte_glpi",
                    "ZIMBRA_HOST": "zimbra.example.local",
                    "ZIMBRA_PORT": "587",
                },
            )

            proc_text = subprocess.run(
                [str(SCRIPT_PATH)],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc_text.returncode, 0, proc_text.stderr)
            for idx in range(1, 8):
                self.assertIn(f"[{idx}/7]", proc_text.stdout)

            for args, mode_env in (
                (["--format", "json"], env),
                ([], {**env, "OUTPUT_FORMAT": "json"}),
            ):
                with self.subTest(args=args, output_format=mode_env.get("OUTPUT_FORMAT")):
                    proc_json = subprocess.run(
                        [str(SCRIPT_PATH), *args],
                        env=mode_env,
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    self.assertEqual(proc_json.returncode, 0, proc_json.stderr)
                    parsed = json.loads(proc_json.stdout)
                    self.assertIsNotNone(parsed)
                    for idx in range(1, 8):
                        self.assertIn(f"{idx}/7", proc_json.stdout)

    def test_env_aliases_and_cli_flags(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            stub_dir = Path(tmp)
            curl_marker = stub_dir / "curl_calls.log"
            _create_standard_stubs(stub_dir, curl_marker=curl_marker)

            alias_env = _base_env(
                stub_dir,
                {
                    "EVOLUTION_CONTAINER_NAME": "evo_alias_container",
                    "EVOLUTION_BASE_URL": "http://127.0.0.1:8081",
                    "EVOLUTION_API_KEY": "alias-key-123",
                    "EVOLUTION_INSTANCE_NAME": "suporte_alias",
                    "ZIMBRA_SMTP_HOST": "smtp.alias.local",
                    "ZIMBRA_SMTP_PORT": "587",
                },
            )
            proc_alias = subprocess.run(
                [str(SCRIPT_PATH)],
                env=alias_env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc_alias.returncode, 0, proc_alias.stderr)
            self.assertTrue(curl_marker.is_file(), "curl não foi chamado via aliases")
            self.assertIn("suporte_alias", curl_marker.read_text(encoding="utf-8"))

            curl_marker.unlink()
            proc_cli = subprocess.run(
                [
                    str(SCRIPT_PATH),
                    "--evolution-container",
                    "evo_cli_container",
                    "--evolution-url",
                    "http://127.0.0.1:8082",
                    "--instance",
                    "suporte_cli",
                    "--zimbra-host",
                    "smtp.cli.local",
                    "--zimbra-port",
                    "465",
                ],
                env=_base_env(stub_dir, {"EVOLUTION_API_KEY": "cli-key-123"}),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc_cli.returncode, 0, proc_cli.stderr)
            self.assertTrue(curl_marker.is_file(), "curl não foi chamado via flags CLI")
            self.assertIn("suporte_cli", curl_marker.read_text(encoding="utf-8"))

    def test_secret_sanitization_no_leak_in_text_or_json(self) -> None:
        secrets = (
            "secret-test-key-999",
            "tok-123",
            "pw-abc",
            "inst-tok-456",
            "Bearer xyz",
        )
        with tempfile.TemporaryDirectory() as tmp:
            stub_dir = Path(tmp)
            _create_standard_stubs(stub_dir, container_apikey="secret-test-key-999")
            env = _base_env(
                stub_dir,
                {
                    "EVOLUTION_CONTAINER": "evolution_api",
                    "EVOLUTION_URL": "http://127.0.0.1:8080",
                    "EVOLUTION_API_KEY": "secret-test-key-999",
                    "INSTANCE_NAME": "suporte_glpi",
                    "ZIMBRA_HOST": "zimbra.example.local",
                    "ZIMBRA_PORT": "587",
                },
            )

            for args in ([], ["--format", "json"]):
                with self.subTest(args=args):
                    proc = subprocess.run(
                        [str(SCRIPT_PATH), *args],
                        env=env,
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    self.assertEqual(proc.returncode, 0, proc.stderr)
                    combined = f"{proc.stdout}\n{proc.stderr}"
                    for secret in secrets:
                        self.assertNotIn(secret, combined)
                    self.assertIn("***REDACTED***", proc.stdout)

    def test_use_container_apikey_without_leaking_secret(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            stub_dir = Path(tmp)
            curl_marker = stub_dir / "curl_calls.log"
            _create_standard_stubs(
                stub_dir,
                container_apikey="container-secret-777",
                curl_marker=curl_marker,
            )
            env = _base_env(
                stub_dir,
                {
                    "EVOLUTION_CONTAINER": "evolution_api",
                    "EVOLUTION_URL": "http://127.0.0.1:8080",
                    "EVOLUTION_API_KEY": "",
                    "INSTANCE_NAME": "suporte_glpi",
                },
            )
            proc = subprocess.run(
                [str(SCRIPT_PATH), "--use-container-apikey"],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertTrue(curl_marker.is_file(), "curl deveria ter sido chamado com --use-container-apikey")
            combined = f"{proc.stdout}\n{proc.stderr}"
            self.assertNotIn("container-secret-777", combined)

    def test_graceful_degradation_docker_unavailable_and_missing_vars(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            stub_dir = Path(tmp)
            _create_standard_stubs(stub_dir, docker_info_fail=True)
            env_docker_down = _base_env(
                stub_dir,
                {
                    "EVOLUTION_CONTAINER": "evolution_api",
                    "EVOLUTION_URL": "http://127.0.0.1:8080",
                    "EVOLUTION_API_KEY": "secret-test-key-999",
                    "ZIMBRA_HOST": "zimbra.example.local",
                    "ZIMBRA_PORT": "587",
                },
            )
            proc_down = subprocess.run(
                [str(SCRIPT_PATH)],
                env=env_docker_down,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc_down.returncode, 0, proc_down.stderr)
            self.assertIn("DOCKER_UNAVAILABLE", proc_down.stdout)
            self.assertIn("[5/7]", proc_down.stdout)
            self.assertIn("6.9G", proc_down.stdout)
            self.assertIn("[7/7]", proc_down.stdout)
            self.assertIn("5432", proc_down.stdout)

            proc_missing = subprocess.run(
                [str(SCRIPT_PATH)],
                env=_base_env(stub_dir),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc_missing.returncode, 0, proc_missing.stderr)
            self.assertIn("SKIPPED", proc_missing.stdout)


if __name__ == "__main__":
    unittest.main()
