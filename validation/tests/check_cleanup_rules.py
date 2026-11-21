
import contextlib
import io
import sqlite3
import stat
import sys
import tempfile
import time

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import cleanup_flows

REMOTE = cleanup_flows.REMOTE_DIR
NOW = time.time()
DAY = 86400

OLD = NOW - 9 * DAY
RECENT = NOW - 1 * DAY


def entry(name, size, modified):
    return SimpleNamespace(
        filename=name,
        st_size=size,
        st_mtime=modified,
        st_mode=stat.S_IFREG | 0o644,
    )


# Simulated files on LAB-MONITOR.
entries = [
    entry("flows-old.csv", 100, OLD),
    entry("flows-old.csv.done", 0, OLD),

    entry("flows-recent.csv", 100, RECENT),
    entry("flows-recent.csv.done", 0, RECENT),

    entry("flows-active.csv", 100, OLD),

    entry("flows-unimported.csv", 100, OLD),
    entry("flows-unimported.csv.done", 0, OLD),

    entry("flows-mismatch.csv", 100, OLD),
    entry("flows-mismatch.csv.done", 0, OLD),

    entry("pilot.csv", 300, OLD),
]


class FakeSFTP:
    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def listdir_attr(self, path):
        assert path == REMOTE
        return entries



class FakeSSH:
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()

    def open_sftp(self):
        return FakeSFTP()

    def close(self):
        pass


with tempfile.TemporaryDirectory() as temp:
    database = Path(temp) / "test_flows.db"

    with contextlib.closing(sqlite3.connect(database)) as db, db:
        db.execute("""
            CREATE TABLE checkpoints (
                source_file TEXT PRIMARY KEY,
                byte_offset INTEGER
            )
        """)

        checkpoints = {
            "flows-old.csv": 100,
            "flows-recent.csv": 100,
            "flows-active.csv": 100,
            "flows-mismatch.csv": 90,
            "pilot.csv": 300,
        }

        db.executemany(
            "INSERT INTO checkpoints VALUES (?, ?)",
            [
                (f"{REMOTE}/{name}", offset)
                for name, offset in checkpoints.items()
            ],
        )

    output_buffer = io.StringIO()

    with (
        patch.object(cleanup_flows, "DATABASE", database),
        patch.object(
            cleanup_flows,
            "connect_ssh",
            return_value=FakeSSH(),
        ),
        contextlib.redirect_stdout(output_buffer),
    ):
        cleanup_flows.main()

    output = output_buffer.getvalue()
    lines = output.splitlines()

    expectations = {
        "flows-old.csv": "ELIGIBLE - dry run only",
        "flows-recent.csv": "WAIT - retention period",
        "flows-active.csv": "PROTECTED - no completion marker",
        "flows-unimported.csv": "PROTECTED - not imported",
        "flows-mismatch.csv": "PROTECTED - checkpoint mismatch",
        "pilot.csv": "PRESERVE - legacy file",
    }

    for name, expected in expectations.items():
        index = lines.index(name)
        actual = lines[index + 3].strip()

        passed = actual == f"Status: {expected}"
        print(
            f"{name}:",
            "PASS" if passed else f"FAIL ({actual})",
        )
        assert passed

    assert "Eligible files: 1" in output

    print("Eligible files: 1")
    print("RESULT: PASS")
