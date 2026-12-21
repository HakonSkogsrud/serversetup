from pathlib import Path
import subprocess
import tempfile
import unittest

import jinja2
import yaml

ROOT = Path(__file__).resolve().parents[1]
PRIMARY = ROOT / "playbooks/proxmox_primary"


def load(name):
    return yaml.safe_load((PRIMARY / name).read_text())


class WorkflowTest(unittest.TestCase):
    def test_manual_workflow(self):
        spec = yaml.load((ROOT / ".github/workflows/uptimekuma.yml").read_text(), Loader=yaml.BaseLoader)
        self.assertEqual(list(spec["on"]), ["workflow_dispatch"])
        options = spec["on"]["workflow_dispatch"]["inputs"]["operation"]["options"]
        plays = load("uptimekuma.yml")[:2] + load("uptimekuma_control.yml")
        for op in options:
            self.assertTrue(any(op in play["tags"] for play in plays), op)
        for step in spec["jobs"]["kuma"]["steps"]:
            if "run" in step:
                self.assertNotIn("force_recreate", step["run"])
                subprocess.run(["bash", "-n"], input=step["run"], text=True, check=True)

    def test_handoff_order(self):
        tasks = load("uptimekuma_migration.yml")
        steps = tasks[0]["block"]
        self.assertEqual(steps[1]["ansible.builtin.include_tasks"], "uptimekuma_ingress.yml")
        self.assertEqual(steps[2]["ansible.builtin.include_role"]["tasks_from"], "restore.yml")
        self.assertIn("docker-auto-update.service", steps[-2]["ansible.builtin.systemd_service"]["name"])
        self.assertIn("restored.stdout", steps[-1]["ansible.builtin.shell"])
        self.assertIn("docker stop", tasks[2]["ansible.builtin.shell"])

    def test_fencing_and_retirement(self):
        tasks = load("uptimekuma_control.yml")[1]["tasks"]
        shell = next(t["ansible.builtin.shell"] for t in tasks if "missing old" in t["name"])
        stub = """
systemctl() { return 1; }
docker() {
  case "$1" in
    ps) case "$state" in absent) ;; error) return 1 ;; *) echo abc ;; esac ;;
    inspect) echo "$state" ;;
  esac
}
"""
        for state, retired, ok in [("exited no", False, True), ("running no", True, False),
                                   ("absent", False, False), ("absent", True, True), ("error", True, False)]:
            script = jinja2.Template(shell).render(retired={"stat": {"isreg": retired}})
            rc = subprocess.run(["bash", "-c", stub + script], env={"state": state}).returncode
            self.assertEqual(rc == 0, ok, state)

    def test_restore_wrapper(self):
        # Exercise the copy, unpack, digest check and import pipeline without a Docker daemon.
        with tempfile.TemporaryDirectory() as d:
            tmp = Path(d)
            role = ROOT / "roles/uptimekuma/files"
            (tmp / "assets").mkdir()
            (tmp / "assets/db-config.json").write_text('{"type":"embedded-mariadb"}')
            (tmp / "kuma.sql").write_text("SELECT 1;")
            (tmp / "image-id").write_text("sha256:" + "a"*64 + "\n")
            names = ["assets/db-config.json", "image-id", "kuma.sql"]
            (tmp / "SHA256SUMS").write_bytes(subprocess.check_output(["sha256sum", *names], cwd=d))
            subprocess.run(["tar", "-czf", "archive.tar.gz", *names, "SHA256SUMS"], cwd=d, check=True)
            script = (role / "uptimekuma_restore.sh").read_text().replace(
                "/usr/local/bin/uptimekuma_archive.py", f'python3 "{role}/uptimekuma_archive.py"')
            script = script.replace("scratch_parent=/var/tmp", "scratch_parent=$PWD")
            stub = """docker() {
    case "$1" in
      image) cat image-id ;;
      run) [[ "$*" == *"--network=none"* ]] || return 1; echo fake ;;
      exec) if [[ "$2" == -i ]]; then cat >/dev/null; else echo 1; fi ;;
      wait) echo 0 ;;
      rm) return 0 ;;
      *) return 1 ;;
    esac
}
chown() { :; }
"""
            result = subprocess.run(["bash", "-c", stub + script, "test", "archive.tar.gz",
                                     "image", str(tmp / "data"), "rehearse"],
                                    cwd=d, text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("restore verified", result.stdout)
            self.assertFalse((tmp / "data").exists())
