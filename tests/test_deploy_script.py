import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


class DeployScriptTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="yunbot-docs-deploy-")
        self.tmp = Path(self._tmp.name)
        self.remote = self.tmp / "remote.git"
        self.project = self.tmp / "project"
        self.upstream = self.tmp / "upstream"
        self.fakebin = self.tmp / "fakebin"
        self.logs = self.tmp / "logs"
        self.fakebin.mkdir()
        self.logs.mkdir()
        (self.tmp / "home").mkdir()

        self._git(["init", "--bare", "-b", "main", str(self.remote)], cwd=self.tmp)

        (self.project / "scripts").mkdir(parents=True)
        shutil.copy2(
            REPO_ROOT / "scripts" / "deploy.sh",
            self.project / "scripts" / "deploy.sh",
        )
        shutil.copy2(REPO_ROOT / ".gitignore", self.project / ".gitignore")
        (self.project / "requirements.txt").write_text(
            "demo==1\n", encoding="utf-8"
        )
        (self.project / "server").mkdir()
        (self.project / "server" / "index.cjs").write_text(
            "// v1\n", encoding="utf-8"
        )
        (self.project / "ecosystem.config.cjs").write_text(
            "module.exports = { apps: [] };\n", encoding="utf-8"
        )
        (self.project / "scripts" / "sync_docs.py").write_text(
            "# stub\n", encoding="utf-8"
        )
        self._git(["init", "-b", "main"], cwd=self.project)
        self._configure_git(self.project)
        self._git(["add", "."], cwd=self.project)
        self._git(["commit", "-m", "init"], cwd=self.project)
        self._git(
            ["remote", "add", "origin", str(self.remote)], cwd=self.project
        )
        self._git(["push", "-u", "origin", "main"], cwd=self.project)

        self._git(
            ["clone", str(self.remote), str(self.upstream)], cwd=self.tmp
        )
        self._configure_git(self.upstream)
        self._write_fake_commands()

    def tearDown(self):
        self._tmp.cleanup()

    def _git(self, args, *, cwd):
        subprocess.run(
            ["git", *args],
            cwd=cwd,
            check=True,
            text=True,
            capture_output=True,
        )

    def _configure_git(self, cwd):
        self._git(["config", "user.name", "Test"], cwd=cwd)
        self._git(["config", "user.email", "test@example.com"], cwd=cwd)

    def _write_fake_commands(self):
        python3 = self.fakebin / "python3"
        python3.write_text(
            """#!/usr/bin/env bash
if [[ "${1:-}" == "-m" && "${2:-}" == "venv" ]]; then
  mkdir -p .venv/bin
  cat > .venv/bin/python <<'PY'
#!/usr/bin/env bash
if [[ "${1:-}" == "-m" && "${2:-}" == "pip" ]]; then
  echo "pip $*" >> "${FAKE_PIP_LOG:?}"
  [[ "${FAKE_PIP_FAIL:-0}" == "1" ]] && exit 1
  exit 0
fi
exit 0
PY
  chmod +x .venv/bin/python
  cat > .venv/bin/mkdocs <<'MKDOCS'
#!/usr/bin/env bash
echo "mkdocs $*" >> "${FAKE_MKDOCS_LOG:?}"
site=""
prev=""
for arg in "$@"; do
  if [[ "$prev" == "--site-dir" ]]; then site="$arg"; fi
  prev="$arg"
done
[[ "${FAKE_MKDOCS_FAIL:-0}" == "1" ]] && exit 1
mkdir -p "$site"
printf '<div class="doc-cards"></div>' > "$site/index.html"
MKDOCS
  chmod +x .venv/bin/mkdocs
  exit 0
fi
exit 0
""",
            encoding="utf-8",
        )
        curl = self.fakebin / "curl"
        curl.write_text(
            """#!/usr/bin/env bash
echo "$*" >> "${FAKE_CURL_LOG:?}"
if [[ "$*" == *"/healthz"* ]]; then
  if [[ "$*" == *"https://"* ]]; then
    [[ "${FAKE_PUBLIC_FAIL:-0}" == "1" ]] && exit 22
  else
    [[ "${FAKE_HEALTH_FAIL:-0}" == "1" ]] && exit 22
  fi
  printf 'yunbot-docs ok'
  exit 0
fi
if [[ "$*" == *"https://"* ]]; then
  [[ "${FAKE_PUBLIC_FAIL:-0}" == "1" ]] && exit 22
else
  [[ "${FAKE_HEALTH_FAIL:-0}" == "1" ]] && exit 22
fi
printf '<html><div class="doc-cards"></div></html>'
""",
            encoding="utf-8",
        )
        pm2 = self.fakebin / "pm2"
        pm2.write_text(
            """#!/usr/bin/env bash
if [[ "${1:-}" == "describe" ]]; then
  [[ "${FAKE_PM2_EXISTS:-0}" == "1" ]] && exit 0
  exit 1
fi
exit 0
""",
            encoding="utf-8",
        )
        for command in (python3, curl, pm2):
            command.chmod(0o755)

    def run_deploy(self, **overrides):
        env = os.environ.copy()
        env.update(
            {
                "PATH": f"{self.fakebin}:{env['PATH']}",
                "HOME": str(self.tmp / "home"),
                "FAKE_PIP_LOG": str(self.logs / "pip.log"),
                "FAKE_MKDOCS_LOG": str(self.logs / "mkdocs.log"),
                "FAKE_CURL_LOG": str(self.logs / "curl.log"),
                "FAKE_PM2_EXISTS": "0",
                "FAKE_PIP_FAIL": "0",
                "FAKE_HEALTH_FAIL": "0",
                "FAKE_PUBLIC_FAIL": "0",
                "FAKE_MKDOCS_FAIL": "0",
            }
        )
        env.update({key: str(value) for key, value in overrides.items()})
        return subprocess.run(
            ["bash", "scripts/deploy.sh"],
            cwd=self.project,
            env=env,
            text=True,
            capture_output=True,
        )

    def push_upstream(self, files, message="update"):
        for relative, content in files.items():
            path = self.upstream / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            self._git(["add", relative], cwd=self.upstream)
        self._git(["commit", "-m", message], cwd=self.upstream)
        self._git(["push", "origin", "main"], cwd=self.upstream)

    def test_pip_install_retried_after_failed_requirements_update(self):
        first = self.run_deploy()
        self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
        pip_log = self.logs / "pip.log"
        self.assertEqual(len(pip_log.read_text().splitlines()), 1)

        self.push_upstream({"requirements.txt": "demo==2\n"}, "bump reqs")
        failed = self.run_deploy(FAKE_PIP_FAIL="1", FAKE_PM2_EXISTS="1")
        self.assertNotEqual(failed.returncode, 0, failed.stdout + failed.stderr)
        before_retry = len(pip_log.read_text().splitlines())

        retry = self.run_deploy(FAKE_PM2_EXISTS="1")
        self.assertEqual(retry.returncode, 0, retry.stdout + retry.stderr)
        self.assertEqual(
            len(pip_log.read_text().splitlines()),
            before_retry + 1,
            "requirements update must be retried after a failed install",
        )

    def test_server_change_without_restart_runs_health_check_and_rolls_back(self):
        first = self.run_deploy()
        self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
        old_target = os.readlink(self.project / "current")
        curl_log_path = self.logs / "curl.log"
        curl_log_path.unlink()

        self.push_upstream({"server/index.cjs": "// v2\n"}, "server change")
        result = self.run_deploy(FAKE_PM2_EXISTS="1", FAKE_HEALTH_FAIL="1")
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(
            os.readlink(self.project / "current"),
            old_target,
            "failed health check must restore previous current",
        )
        curl_log = curl_log_path.read_text()
        self.assertIn("http://127.0.0.1:4180/healthz", curl_log)

    def test_server_change_without_restart_exits_2_after_health_check(self):
        first = self.run_deploy()
        self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
        curl_log_path = self.logs / "curl.log"
        curl_log_path.unlink()

        self.push_upstream({"server/index.cjs": "// v2\n"}, "server change")
        result = self.run_deploy(FAKE_PM2_EXISTS="1")
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("pm2 reload yunbot-docs", result.stdout + result.stderr)
        curl_log = curl_log_path.read_text()
        self.assertIn("http://127.0.0.1:4180/healthz", curl_log)

    def test_failed_health_check_never_deletes_rollback_target(self):
        first = self.run_deploy()
        self.assertEqual(first.returncode, 0, first.stdout + first.stderr)

        releases = self.project / "releases"
        shutil.rmtree(releases)
        releases.mkdir()
        names = [f"2000010{i}T000000Z-{i}" for i in range(1, 6)]
        for name in names:
            (releases / name).mkdir()
        old_name = names[0]
        current = self.project / "current"
        current.unlink()
        os.symlink(f"releases/{old_name}", current)

        result = self.run_deploy(FAKE_PM2_EXISTS="1", FAKE_HEALTH_FAIL="1")
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue(
            (releases / old_name).is_dir(),
            "health check failure must not delete rollback target",
        )
        self.assertEqual(os.readlink(current), f"releases/{old_name}")


if __name__ == "__main__":
    unittest.main()
