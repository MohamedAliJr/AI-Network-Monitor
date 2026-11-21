
import contextlib
import io
import sqlite3
import stat
import sys
import tempfile
import time

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import cleanup_flows

REMOTE = cleanup_flows.REMOTE_DIR
OLD = time.time() - 9 * 86400
RECENT = time.time() - 1 * 86400


def make_entry(name, size, modified):
    return SimpleNamespace(
        filename=name,
        st_size=size,
        st_mtime=modified,
        st_mode=stat.S_IFREG | 0o644,
    )


def make_files():
    return {
        "flows-old.csv": make_entry(
            "flows-old.csv", 100, OLD
        ),
        "flows-old.csv.done": make_entry(
            "flows-old.csv.done", 0, OLD
        ),
        "flows-recent.csv": make_entry(
            "flows-recent.csv", 100, RECENT
        ),
        "flows-recent.csv.done": make_entry(
            "flows-recent.csv.done", 0, RECENT
        ),
        "flows-active.csv": make_entry(
            "flows-active.csv", 100, OLD
        ),
        "flows-mismatch.csv": make_entry(
            "flows-mismatch.csv", 100, OLD
        ),
        "flows-mismatch.csv.done": make_entry(
            "flows-mismatch.csv.done", 0, OLD
        ),
        "pilot.csv": make_entry(
            "pilot.csv", 300, OLD
        ),
    }


def run_simulation(
    confirmation="DELETE",
    change_size=False,
    fail_on=None,
):
    files = make_files()
    removed = []

    sftp = MagicMock()
    sftp.listdir_attr.return_value = list(files.values())

    def fake_lstat(path):
        name = path.rsplit("/", 1)[-1]

        if change_size and name == "flows-old.csv":
            return make_entry(name, 101, OLD)

        return files[name]

    def fake_remove(path):
        name = path.rsplit("/", 1)[-1]

        if name == fail_on:
            raise OSError("Simulated SFTP deletion failure")

        removed.append(name)
        del files[name]

    sftp.lstat.side_effect = fake_lstat
    sftp.remove.side_effect = fake_remove

    # Make the simulated SFTP context manager return itself.
    sftp.__enter__.return_value = sftp
    sftp.__exit__.return_value = None

    # Make the simulated SSH context manager return itself.
    ssh = MagicMock()
    ssh.__enter__.return_value = ssh
    ssh.__exit__.return_value = None
    ssh.open_sftp.return_value = sftp

    with tempfile.TemporaryDirectory() as directory:
        database = Path(directory) / "test.db"

        with contextlib.closing(
            sqlite3.connect(database)
        ) as db, db:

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

        output = io.StringIO()

        with (
            patch.object(
                cleanup_flows, "DATABASE", database
            ),
            patch.object(
                cleanup_flows,
                "connect_ssh",
                return_value=ssh,
            ),
            patch.object(
                sys,
                "argv",
                ["cleanup_flows.py", "--apply"],
            ),
            patch(
                "builtins.input",
                return_value=confirmation,
            ),
            contextlib.redirect_stdout(output),
        ):
            cleanup_flows.main()

    return removed, files, output.getvalue()


# Test 1: Delete only the eligible CSV and marker.
removed, files, output = run_simulation()

assert set(removed) == {
    "flows-old.csv",
    "flows-old.csv.done",
}
assert "flows-recent.csv" in files
assert "flows-active.csv" in files
assert "flows-mismatch.csv" in files
assert "pilot.csv" in files
assert "CSV files deleted: 1" in output

print("Eligible file deletion: PASS")
print("Protected files preserved: PASS")


# Test 2: File changes after initial verification.
removed, files, output = run_simulation(
    change_size=True
)

assert removed == []
assert "flows-old.csv" in files
assert "SKIPPED - conditions changed" in output

print("Changed-file protection: PASS")


# Test 3: User refuses confirmation.
removed, files, output = run_simulation(
    confirmation="NO"
)

assert removed == []
assert "Cancelled. No files deleted." in output

print("Deletion cancellation: PASS")


# Test 4: Marker deletion fails.
removed, files, output = run_simulation(
    fail_on="flows-old.csv.done"
)

assert removed == []
assert "flows-old.csv" in files
assert "flows-old.csv.done" in files
assert "FAILED:" in output

print("Marker deletion failure: PASS")


# Test 5: CSV deletion fails after marker removal.
removed, files, output = run_simulation(
    fail_on="flows-old.csv"
)

assert removed == ["flows-old.csv.done"]
assert "flows-old.csv" in files
assert "flows-old.csv.done" not in files
assert "Manual review required" in output

print("CSV deletion failure: PASS")

print("RESULT: PASS")
