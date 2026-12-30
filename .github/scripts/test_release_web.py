"""Run the EC2 release shell with fake AWS and Docker; no live services touched."""

import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile
import unittest


def shell_path(path):
    value = Path(path).as_posix()
    if os.name == "nt":
        return "/" + value[0].lower() + value[2:]
    return value


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.bash = "C:/Program Files/Git/bin/bash.exe" if os.name == "nt" else shutil.which("bash")
        if not self.bash or not Path(self.bash).exists():
            self.skipTest("Bash is required")
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        (self.root / "docker-compose.yml").write_text("services: {}\n")
        self.write_command("aws", "printf 'test-token'\n")
        self.write_command("flock", 'exit "${LOCK_RESULT:-0}"\n')
        self.write_command("sleep", "exit 0\n")
        self.write_command("curl", '''
printf '%s\\n' "$*" >> "$TEST_ROOT/curl-calls"
if [[ -f "$TEST_ROOT/traefik-restarted" ]]; then
  exit "${API_RETEST_RESULT:-0}"
fi
exit "${API_RESULT:-0}"
''')
        self.write_command("docker", '''
test -f "$DOCKER_CONFIG/config.json" || exit 91
printf '%s' "$DOCKER_CONFIG" > "$TEST_ROOT/config-path"
printf '%s\\n' "$*" >> "$TEST_ROOT/docker-calls"
case "$*" in
  *" restart traefik") touch "$TEST_ROOT/traefik-restarted"; exit "${RESTART_RESULT:-0}" ;;
  *" ps -q nationalactswww") printf 'container-123\\n' ;;
  "inspect "*) printf 'sha256:previous-image\\n' ;;
  *" pull nationalactswww") exit "${PULL_RESULT:-0}" ;;
  *" exec -T nationalactswww "*)
    test -f "$TEST_ROOT/curl-calls" || exit 92
    if [[ "${API_RESULT:-0}" != 0 ]]; then
      test -f "$TEST_ROOT/traefik-restarted" || exit 93
    fi
    exit "${READY_RESULT:-0}" ;;
esac
''')

    def write_command(self, name, body):
        path = self.bin / name
        path.write_bytes(("#!/usr/bin/env bash\nset -eu\n" + body).encode())
        path.chmod(0o755)

    def run_release(self, **settings):
        script = Path(__file__).resolve().parents[2] / "aws/release-web.sh"
        env = {
            **os.environ,
            "TEST_ROOT": shell_path(self.root),
            "WEB_IMAGE": "804363746695.dkr.ecr.us-east-1.amazonaws.com/"
            "nationalactsvip/nationalactswww@sha256:" + "a" * 64,
            **settings,
        }
        command = f"export PATH={shlex.quote(shell_path(self.bin))}:$PATH; bash {shlex.quote(shell_path(script))}"
        return subprocess.run(
            [self.bash, "-c", command], cwd=self.root, env=env,
            capture_output=True, text=True, timeout=120,
        )

    def assert_credentials_removed(self):
        path = (self.root / "config-path").read_text()
        check = subprocess.run([self.bash, "-c", f"test ! -e {shlex.quote(path)}"], timeout=10)
        self.assertEqual(check.returncode, 0)

    def test_pulls_before_replacement_preserves_rollback_and_checks_http(self):
        result = self.run_release()
        self.assertEqual(result.returncode, 0, result.stderr)
        calls = (self.root / "docker-calls").read_text()
        self.assertLess(calls.index("pull nationalactswww"), calls.index("up -d --no-deps"))
        self.assertIn("up -d --no-deps --no-build nationalactswww", calls)
        self.assertIn("exec -T nationalactswww node -e", calls)
        self.assertNotIn(" rm ", calls)
        self.assertNotIn("nationalactsapi", calls)
        release = next((self.root / ".releases").glob("web-*/"))
        self.assertEqual((release / "status").read_text().strip(), "successful")
        self.assertIn("sha256:previous-image", (release / "previous-compose.yml").read_text())
        self.assertTrue((self.root / ".releases/web-compose.yml").exists())
        self.assertEqual((self.root / "docker-compose.yml").read_text(), "services: {}\n")
        self.assert_credentials_removed()

    def test_pull_failure_leaves_running_service_alone(self):
        result = self.run_release(PULL_RESULT="1")
        self.assertNotEqual(result.returncode, 0)
        calls = (self.root / "docker-calls").read_text()
        self.assertNotIn("up -d", calls)
        self.assertFalse((self.root / ".releases/web-compose.yml").exists())
        self.assert_credentials_removed()

    def test_healthy_api_does_not_restart_traefik(self):
        result = self.run_release()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("restart traefik", (self.root / "docker-calls").read_text())
        checks = (self.root / "curl-calls").read_text().splitlines()
        self.assertEqual(len(checks), 1)
        self.assertIn("--max-time 5 https://api.nationalactsvip.com/", checks[0])

    def test_failed_api_restarts_traefik_and_retests(self):
        result = self.run_release(API_RESULT="28")
        self.assertEqual(result.returncode, 0, result.stderr)
        calls = (self.root / "docker-calls").read_text()
        self.assertEqual(calls.count("restart traefik"), 1)
        self.assertIn("compose -f docker-compose.yml restart traefik", calls)
        self.assertLess(calls.index("restart traefik"), calls.index("exec -T nationalactswww"))
        self.assertEqual(len((self.root / "curl-calls").read_text().splitlines()), 2)

    def test_failed_api_retest_fails_release(self):
        result = self.run_release(API_RESULT="28", API_RETEST_RESULT="22")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("API check failed after restarting Traefik", result.stderr)
        self.assertNotIn("exec -T nationalactswww", (self.root / "docker-calls").read_text())
        release = next((self.root / ".releases").glob("web-*/"))
        self.assertEqual((release / "status").read_text().strip(), "api-check-failed")
        self.assertFalse((self.root / ".releases/web-compose.yml").exists())
        self.assert_credentials_removed()

    def test_traefik_restart_failure_fails_release(self):
        result = self.run_release(API_RESULT="28", RESTART_RESULT="1")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(len((self.root / "curl-calls").read_text().splitlines()), 1)
        self.assertFalse((self.root / ".releases/web-compose.yml").exists())

    def test_readiness_failure_keeps_previous_successful_override(self):
        state = self.root / ".releases"
        state.mkdir()
        current = state / "web-compose.yml"
        current.write_text("previous successful override")
        result = self.run_release(READY_RESULT="1")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Website readiness failed", result.stderr)
        self.assertEqual(current.read_text(), "previous successful override")
        release = next(state.glob("web-*/"))
        self.assertEqual((release / "status").read_text().strip(), "readiness-failed")
        self.assert_credentials_removed()

    def test_lock_contention_prevents_docker_operations(self):
        result = self.run_release(LOCK_RESULT="1")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Another release/rollback is running", result.stderr)
        self.assertFalse((self.root / "docker-calls").exists())


if __name__ == "__main__":
    unittest.main()
