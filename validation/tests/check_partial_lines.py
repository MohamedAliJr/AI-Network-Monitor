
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

REMOTE_FILE = "/test/flows-partial.csv"

HEADER = (
    "src_ip,dst_ip,src_port,dst_port,protocol,timestamp\n"
).encode()

ROW1 = (
    "10.10.50.10,10.10.50.20,50001,80,6,2026-11-21 15:00:00\n"
).encode()

ROW2 = (
    "10.10.50.10,10.10.50.20,50002,80,6,2026-11-21 15:00:01\n"
).encode()


class FakeSFTP:
    def __init__(self, data):
        self.data = data

    def stat(self, path):
        return SimpleNamespace(st_size=len(self.data))

    def open(self, path, mode):
        return io.BytesIO(self.data)


db = sqlite3.connect(":memory:")
initialize_database(db)

# First read: complete first record, incomplete second.
sftp = FakeSFTP(HEADER + ROW1 + ROW2[:25])

first = receive_one_file(sftp, db, REMOTE_FILE)

offset1 = db.execute(
    "SELECT byte_offset FROM checkpoints"
).fetchone()[0]

print("First read imported:", first)
print("Checkpoint excludes partial line:",
      offset1 == len(HEADER + ROW1))

# Retry without any new bytes.
retry = receive_one_file(sftp, db, REMOTE_FILE)
print("Retry imported:", retry)

# Complete the second CSV record.
sftp.data = HEADER + ROW1 + ROW2

second = receive_one_file(sftp, db, REMOTE_FILE)

count = db.execute(
    "SELECT COUNT(*) FROM flows"
).fetchone()[0]

offset2 = db.execute(
    "SELECT byte_offset FROM checkpoints"
).fetchone()[0]

print("After completion imported:", second)
print("Total stored flows:", count)

passed = (
    first == 1
    and offset1 == len(HEADER + ROW1)
    and retry == 0
    and second == 1
    and count == 2
    and offset2 == len(sftp.data)
)

print("RESULT:", "PASS" if passed else "FAIL")

db.close()
