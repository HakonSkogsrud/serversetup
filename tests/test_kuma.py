"""Offline regression tests. Run with python -m unittest discover -s tests."""
from pathlib import Path
import shlex
import subprocess
import tempfile
import unittest

from jinja2 import Environment, StrictUndefined, meta


ROOT = Path(__file__).resolve().parents[1]
ROLES = ROOT / "roles"
HELPER = ROLES / "uptimekuma/files/push.sh"


def render(path, **options):
    env = Environment(trim_blocks=True, undefined=StrictUndefined)
    env.filters.update(quote=shlex.quote, ternary=lambda condition, yes, no: yes if condition else no)
    source = path.read_text()
    values = {name: "mock" for name in meta.find_undeclared_variables(env.parse(source))}
    values.update(
        lookup=lambda plugin, filename: Path(filename).read_text().rstrip(),
        role_path=str(path.parents[1]),
        template={"user": "mock"},
        vms={"backupserver": {"ip": "mock"}},
        create_template_vm_templates=[dict.fromkeys(
            "version vmid name image_url image_filename checksum_url".split(), "mock")],
        disk_health_drives=["nvme0"],
        docker_auto_update_compose_paths=["stack/docker-compose.yml"],
        internet_monitor_targets=[{"name": "test", "ip": "127.0.0.1"}],
        sanoid_datasets=["storage/a", "storage/b"],
    )
    values.update(options)
    return env.from_string(source).render(values)


class HeartbeatTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.pushes = self.work / "pushes"
        self.bin = self.work / "bin"
        self.bin.mkdir()
        self.stub("logger", "cat >/dev/null")
        self.stub("curl", """printf '%q ' "$@" >> "$PUSH_LOG"\necho >> "$PUSH_LOG"
printf '%s\\n%s' "$BODY" "${HTTP-200}"
exit "${RC-0}" """)

    def stub(self, name, body):
        path = self.bin / name
        path.write_text("#!/bin/bash\n" + body + "\n")
        path.chmod(0o755)

    def script(self, role, **kwargs):
        return render(next((ROLES / role / "templates").glob("*.sh.j2")), **kwargs)

    def check(self, source, success, count=0, **env):
        self.pushes.unlink(missing_ok=True)
        result = subprocess.run(
            ["bash", "-c", 'export PATH="$STUBS:/usr/bin:/bin"\n' + source],
            stdin=subprocess.DEVNULL, cwd=self.work, capture_output=True, text=True, timeout=8,
            env={"STUBS": str(self.bin), "PUSH_LOG": str(self.pushes),
                 "BODY": '{"ok":true}', **env},
        )
        self.assertEqual(result.returncode == 0, success, result.stderr)
        calls = self.pushes.read_text().splitlines() if self.pushes.exists() else []
        self.assertEqual(len(calls), count, result.stderr)
        return calls

    def test_syntax(self):
        for path in ROLES.glob("*/templates/*.sh.j2"):
            with self.subTest(path=path):
                subprocess.run(["bash", "-n"], input=render(path), text=True, check=True)

    def test_response(self):
        source = HELPER.read_text() + '\nkuma_push mock'
        for failure in ({"RC": "7"}, {"HTTP": "500"}, {"HTTP": "302"},
                        {"BODY": '{"ok":false}'}, {"BODY": "html"}):
            self.check(source, False, 1, **failure)
        self.check(source, True, 1)

    def test_sanoid(self):
        source = self.script("sanoid").replace("/run/sanoid-kuma-day", "marker")
        self.stub("zfs", """
if [[ $* == *filesystem* ]]; then
    printf '%s\\n' storage/a storage/b storage/a/sub
else
    for ds in $SNAPS; do echo "$ds@autosnap_$(date -u +%F)_00:00:00_daily"; done
fi""")
        self.check(source, False, SNAPS="storage/a storage/b")
        complete = "storage/a storage/b storage/a/sub"
        self.check(source, False, 1, SNAPS=complete, HTTP="500")
        self.check(source, True, 1, SNAPS=complete)
        self.check(source, True, 0, SNAPS=complete)

    def test_smart(self):
        source = self.script("disk_health", disk_health_temp_max=55,
                             disk_health_nvme_pct_used_max=90, disk_health_nvme_spare_min=10)
        source = source.replace('[ ! -b "$drive" ]', 'false')
        self.stub("smartctl", """
case $1 in
-H) echo "SMART overall-health self-assessment test result: PASSED";;
-A) echo "$ATTRS"; exit "${ERR:-0}";;
esac""")
        data = "Percentage Used: 1%\nAvailable Spare: 100%\nTemperature: 47 Celsius"
        self.check(source, True, 1, ATTRS=data)
        self.check(source, False, ATTRS=data, ERR="2")
        self.check(source, False, ATTRS=data.splitlines()[0])
        self.check(source, False, ATTRS=data.replace("47", "66"))

    def test_dns_independent_monitors(self):
        self.stub("dig", """
if [[ $3 == flurry.com ]]; then echo 0.0.0.0
elif [[ $1 == @bad ]]; then echo ";; no servers could be reached"; exit 9
else echo 1.2.3.4; fi""")
        source = self.script("pihole_health", pihole_health_main_ip="bad",
                             pihole_health_secondary_uptimekuma_push_url="secondary")
        calls = self.check(source, False, 1)
        self.assertIn("secondary", calls[0])

    def test_compose(self):
        (self.work / "stack").mkdir()
        (self.work / "stack/docker-compose.yml").touch()
        self.stub("docker", """
case "$*" in
"compose pull") exit "${PULL:-0}";;
"compose up -d --wait --wait-timeout 180") exit "${UP:-0}";;
*) exit 2;;
esac""")
        source = self.script("docker_auto_update")
        self.check(source, False, PULL="1")
        self.check(source, False, UP="1")
        self.check(source, False, 1, RC="7")
        self.check(source, True, 1)

    def test_couchdb(self):
        self.stub("mountpoint", 'exit "${UNMOUNTED:-0}"')
        self.stub("docker", "echo couchdb")
        source = self.script("couchdb", couchdb_backup_path=str(self.work / "backup"),
                             couchdb_storage_path=str(self.work))
        (self.work / "data").mkdir()
        self.check(source, False)
        (self.work / "data/db.couch").write_text("data")
        self.check(source, False, UNMOUNTED="1")
        self.check(source, True, 1)

    def test_vaultwarden(self):
        self.stub("mountpoint", 'exit "${UNMOUNTED:-0}"')
        self.stub("sqlite3", """
case "$3" in
.backup*) echo data > "$(echo "$3" | cut -d"'" -f2)";;
PRAGMA*) echo "$INTEGRITY";;
esac""")
        source = self.script("vaultwarden", vaultwarden_backup_dir=str(self.work),
                             vaultwarden_backup_data_dir=str(self.work))
        (self.work / "rsa_key.pem").write_text("key")
        self.check(source, False)
        (self.work / "db.sqlite3").write_text("db")
        self.check(source, False, UNMOUNTED="1", INTEGRITY="ok")
        self.check(source, False, INTEGRITY="corrupt")
        self.assertFalse(list(self.work.glob("vw_*")))
        self.check(source, True, 1, INTEGRITY="ok")

    def test_syncoid(self):
        source = self.script("syncoid").replace("/usr/sbin/syncoid", "syncoid")
        source = source.replace("/var/run/syncoid-backup.lock", "backup.lock")
        self.stub("ssh", """
if [[ $* == *"export wdred"* && $FAIL_EXPORT ]]; then exit 1; fi
if [[ $* == *sgblack* && ! $BOTH ]]; then exit 1; fi
exit 0""")
        self.stub("syncoid", '[[ ! $FAIL_DATA || $* != *wdred/backup/smb* ]]')
        self.check(source, True, 1)
        self.check(source, False, FAIL_DATA="yes")
        self.check(source, True, 1, FAIL_DATA="yes", BOTH="yes")
        self.check(source, False, FAIL_EXPORT="yes", BOTH="yes")

    def test_immich_restart(self):
        source = self.script("immich", immich_project_dir=str(self.work),
                             immich_backup_uptimekuma_push_url="mock?status=up")
        source = source.replace("/mnt/storage/smb", str(self.work))
        self.stub("mountpoint", "exit 0")
        self.assertNotIn("/mnt/storage", source)
        self.stub("rsync", 'exit "${SYNC:-0}"')
        self.stub("docker", """
case "$*" in
"compose up -d --wait --wait-timeout 180")
    if [[ -e stopped ]]; then exit "${RESTART:-0}"; fi;;
"compose down") touch stopped;;
"exec immich_postgres "*) echo dump;;
*) exit 1;;
esac""")
        self.assertIn("status=up", self.check(source, True, 1)[0])
        self.assertIn("status=down", self.check(source, False, 1, SYNC="1")[0])
        (self.work / "stopped").unlink()
        self.assertIn("status=down", self.check(source, False, 1, RESTART="1")[0])

    def test_probe(self):
        source = self.script("mount_probe", mount_probe_path=str(self.work),
                             mount_probe_check_timeout_seconds=3,
                             mount_probe_skip_recheck_after_failure_on_same_boot=False,
                             mount_probe_state_file="state", mount_probe_dump_dir="logs")
        source = source.replace('capture_diagnostics "$DUMP_FILE"', ':')
        self.stub("systemd-run", """
while [[ $# -gt 0 && $1 != /bin/bash ]]; do shift; done
[[ $1 == /bin/bash ]] || exit 1
exec "$@" """)
        self.stub("mountpoint", 'exit "${UNMOUNTED:-0}"')
        self.check(source, False, UNMOUNTED="1")
        self.check(source, True, 1)

    def test_internet(self):
        source = self.script("internet_monitor").replace("/var/run/internet_monitor.state", "state")
        self.stub("ping", 'exit "${DOWN:-0}"')
        self.check(source, False, DOWN="1")
        self.check(source, True, 1)

    def test_kuma_backup_failure_and_manual_mode(self):
        self.stub("mountpoint", "exit 1")
        source = self.script("uptimekuma")
        self.assertIn("status=down", self.check(source, False, 1)[0])
        self.check("set -- --manual\n" + source, False)

    def test_nextcloud(self):
        self.stub("findmnt", "exit 0")
        self.stub("docker", """
case "$*" in
*" pg_dump "*) echo dump;;
*" pg_restore "*) cat >/dev/null; exit "${RESTORE:-0}";;
*" maintenance:mode --off") exit "${RESUME:-0}";;
esac""")
        (self.work / "config.php").write_text("config")
        source = self.script("nextcloud", nextcloud_backup_path=str(self.work),
                             nextcloud_backup_retention_days=7, nextcloud_config_path=str(self.work))
        source = source.replace("/run/lock", str(self.work))
        self.check(source, False, RESTORE="1")
        self.check(source, False, RESUME="1")
        self.check(source, True, 1)
        self.check(source, False, 1, HTTP="500")

    def test_no_templates(self):
        source = self.script("create_template_vm", create_template_vm_templates=[])
        source = source.replace("/run/lock", str(self.work))
        self.check(source, False)
