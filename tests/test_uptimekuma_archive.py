import io
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path


VALIDATOR = (
    Path(__file__).resolve().parents[1]
    / "roles/uptimekuma/files/uptimekuma_archive.py"
)


class UptimeKumaArchiveTest(unittest.TestCase):
    def test_validates_checksums_and_rejects_unsafe_paths(self):
        with tempfile.TemporaryDirectory() as temp:
            fixture = Path(temp)
            entries = ["assets/db-config.json", "image-id", "kuma.sql"]
            (fixture / "assets").mkdir()
            (fixture / entries[0]).write_text('{"type":"embedded-mariadb"}\n')
            (fixture / entries[1]).write_text("sha256:" + "a" * 64 + "\n")
            (fixture / entries[2]).write_text("CREATE DATABASE kuma;\n")
            manifest = subprocess.check_output(["sha256sum", *entries], cwd=fixture)
            (fixture / "SHA256SUMS").write_bytes(manifest)
            entries.append("SHA256SUMS")
            archive = fixture / "backup.tar.gz"

            cases = (
                ("intact", None, 0),
                ("tampered", "kuma.sql", 1),
                ("path traversal", "assets/../../out-of-tree", 1),
            )
            for index, (name, invalid_entry, expected_status) in enumerate(cases):
                with self.subTest(name=name):
                    with tarfile.open(archive, "w:gz") as bundle:
                        for entry in entries:
                            if entry != invalid_entry:
                                bundle.add(fixture / entry, arcname=entry)
                        if invalid_entry:
                            payload = b"unexpected contents"
                            member = tarfile.TarInfo(invalid_entry)
                            member.size = len(payload)
                            bundle.addfile(member, io.BytesIO(payload))
                    destination = fixture / f"restored-{index}"
                    destination.mkdir()
                    result = subprocess.run(
                        [sys.executable, VALIDATOR, archive, destination],
                        text=True,
                        capture_output=True,
                        check=False,
                    )
                    self.assertEqual(result.returncode, expected_status, result.stderr)
                    self.assertFalse((fixture / "out-of-tree").exists())


if __name__ == "__main__":
    unittest.main()
