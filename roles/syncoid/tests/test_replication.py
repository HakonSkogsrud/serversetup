import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from jinja2 import Template


TEMPLATE = Path(__file__).resolve().parents[1] / "templates" / "syncoid.sh.j2"
STUB = """#!/bin/bash
case "${0##*/}" in
    ssh)
        remote_command=${!#}
        case "$remote_command" in
            "echo "*) exit 0 ;;
            *" list -H "*) exit 1 ;;
            *" import "*)
                pool=${remote_command##* }
                [[ " $AVAILABLE_POOLS " == *" $pool "* ]]
                ;;
            *" status "*) [[ "${!#}" != *" status $OFFLINE_POOL |"* ]] ;;
            *" load-key "*|*" export "*) exit 0 ;;
            *) exit 99 ;;
        esac
        ;;
    syncoid)
        destination=${!#}
        [[ " $FAILED_DESTINATIONS " != *" ${destination#*:} "* ]]
        ;;
    logger)
        if [ "$#" -gt 4 ]; then
            printf '%s\n' "${!#}"
        else
            cat
        fi
        ;;
    curl)
        echo heartbeat >> "$HEARTBEATS"
        echo 200
        ;;
esac
"""


class ReplicationTest(unittest.TestCase):
    def run_backup(self, available="", failed="", offline=""):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            stub = directory / "stub"
            stub.write_text(STUB)
            stub.chmod(0o755)
            for command in ("ssh", "syncoid", "logger", "curl"):
                (directory / command).symlink_to(stub)

            script = directory / "backup.sh"
            heartbeats = directory / "heartbeats"
            rendered = Template(TEMPLATE.read_text()).render(
                syncoid_script_name="syncoid-test",
                vms={"backupserver": {"ip": "backupserver"}},
                syncoid_uptimekuma_push_url="https://example.invalid/push",
            )
            script.write_text(
                rendered.replace("/var/run/syncoid-backup.lock", str(directory / "lock"))
                .replace("/usr/sbin/syncoid", str(directory / "syncoid"))
            )
            result = subprocess.run(
                ["bash", str(script)],
                env={
                    **os.environ,
                    "PATH": f"{directory}{os.pathsep}{os.environ['PATH']}",
                    "AVAILABLE_POOLS": available,
                    "FAILED_DESTINATIONS": failed,
                    "OFFLINE_POOL": offline,
                    "HEARTBEATS": str(heartbeats),
                },
                capture_output=True,
                text=True,
                timeout=10,
            )
            self.assertEqual(result.stderr, "")
            return result, heartbeats.read_text().splitlines() if heartbeats.exists() else []

    def test_no_available_pool(self):
        result, heartbeats = self.run_backup(available="sgblack", offline="sgblack")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(heartbeats, [])
        self.assertIn("Failed to import pool 'wdred', skipping", result.stdout)
        self.assertIn("Pool 'sgblack' is not ONLINE, skipping", result.stdout)
        self.assertIn("no pool received all configured datasets", result.stdout)

    def test_partial_replication_across_pools(self):
        result, heartbeats = self.run_backup(
            available="wdred sgblack",
            failed="wdred/backup/syncthing sgblack/backup/smb",
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(heartbeats, [])
        self.assertIn("Backup of 'syncthing' to 'wdred' failed", result.stdout)
        self.assertIn("Backup of 'smb' to 'sgblack' failed", result.stdout)
        self.assertIn("Backup of 'nextcloud' to 'sgblack' completed", result.stdout)

    def test_complete_replication_to_either_rotating_pool(self):
        for pool, absent in (("wdred", "sgblack"), ("sgblack", "wdred")):
            with self.subTest(pool=pool):
                result, heartbeats = self.run_backup(available=pool)
                self.assertEqual(result.returncode, 0)
                self.assertEqual(heartbeats, ["heartbeat"])
                self.assertIn(f"Failed to import pool '{absent}', skipping", result.stdout)
                for dataset in ("smb", "syncthing", "nextcloud"):
                    self.assertIn(f"Backup of '{dataset}' to '{pool}' completed", result.stdout)

    def test_complete_replication_after_another_pool_fails(self):
        result, heartbeats = self.run_backup(
            available="wdred sgblack", failed="wdred/backup/syncthing"
        )
        self.assertEqual(result.returncode, 0)
        self.assertEqual(heartbeats, ["heartbeat"])
        self.assertIn("Backup of 'syncthing' to 'wdred' failed", result.stdout)
        self.assertIn("Syncoid backup completed successfully on: sgblack", result.stdout)


if __name__ == "__main__":
    unittest.main()
