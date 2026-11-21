
import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import receive_flows

missing = "/test/flows-deleted.csv"
remaining = "/test/flows-remaining.csv"


def fake_receive(sftp, db, path):
    if path == missing:
        raise FileNotFoundError("Simulated deletion")
    return 2


with (
    patch.object(
        receive_flows,
        "list_remote_files",
        return_value=[missing, remaining],
    ),
    patch.object(
        receive_flows,
        "receive_one_file",
        side_effect=fake_receive,
    ),
):
    total, file_count = receive_flows.receive_all_files(
        None, None
    )

assert total == 2
assert file_count == 2

print("Remaining file processed:", total == 2)
print("Receiver continued after deletion: True")
print("RESULT: PASS")
