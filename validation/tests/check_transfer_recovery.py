
import io
import sqlite3
import sys
from pathlib import Path
from types import SimpleNamespace

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from receive_flows import (
    initialize_database,
    receive_one_file,
)

REMOTE_FILE = (
    "/home/vboxuser/AI-Network-Monitor/live/"
    "flows-recovery-test.csv"
)

CSV_DATA = (
    "src_ip,dst_ip,src_port,dst_port,protocol,timestamp\n"
    "10.10.50.10,10.10.50.20,50001,80,6,2026-11-21 15:00:00\n"
    "10.10.50.10,10.10.50.20,50002,80,6,2026-11-21 15:00:01\n"
).encode("utf-8")


class InterruptedFile(io.BytesIO):
    def read(self, *args, **kwargs):
        raise OSError("Simulated SFTP transfer interruption")


class FakeSFTP:
    def __init__(self, fail=False):
        self.fail = fail

    def stat(self, path):
        return SimpleNamespace(st_size=len(CSV_DATA))

    def open(self, path, mode):
        if self.fail:
            return InterruptedFile(CSV_DATA)
        return io.BytesIO(CSV_DATA)


db = sqlite3.connect(":memory:")
initialize_database(db)

# 1. Simulate transfer failure
try:
    receive_one_file(
        FakeSFTP(fail=True), db, REMOTE_FILE
    )
except OSError:
    print("Simulated transfer interruption detected")

count_after_failure = db.execute(
    "SELECT COUNT(*) FROM flows"
).fetchone()[0]

checkpoint_after_failure = db.execute(
    "SELECT COUNT(*) FROM checkpoints"
).fetchone()[0]

print("Flows after failure:", count_after_failure)
print("Checkpoints after failure:", checkpoint_after_failure)

# 2. Retry the same transfer
recovered = receive_one_file(
    FakeSFTP(), db, REMOTE_FILE
)

print("Flows recovered:", recovered)

# 3. Retry again to test duplicates
duplicates = receive_one_file(
    FakeSFTP(), db, REMOTE_FILE
)

print("Duplicate records inserted:", duplicates)

final_count = db.execute(
    "SELECT COUNT(*) FROM flows"
).fetchone()[0]

final_offset = db.execute(
    "SELECT byte_offset FROM checkpoints"
).fetchone()[0]

passed = (
    count_after_failure == 0
    and checkpoint_after_failure == 0
    and recovered == 2
    and duplicates == 0
    and final_count == 2
    and final_offset == len(CSV_DATA)
)

print("Final stored flows:", final_count)
print("RESULT:", "PASS" if passed else "FAIL")

db.close()
