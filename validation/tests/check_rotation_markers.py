
import csv
import sys
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "vendor"))

from cicflowmeter.writer import RotatingCSVWriter


with tempfile.TemporaryDirectory() as directory:
    folder = Path(directory)

    writer = RotatingCSVWriter(
        folder / "flows.csv",
        max_records=2,
    )

    # Generate 5 example flow records.
    for i in range(5):
        writer.write({
            "Source IP": "10.10.50.10",
            "Destination IP": "10.10.50.20",
            "Destination Port": 80,
            "Flow Number": i + 1,
        })

    files = sorted(folder.glob("flows-*.csv"))

    counts = []
    for file in files:
        with file.open(newline="", encoding="utf-8") as f:
            counts.append(len(list(csv.DictReader(f))))

    markers_before = sorted(folder.glob("*.csv.done"))

    print("CSV files created:", len(files))
    print("Records per file:", counts)
    print("Markers before close:", len(markers_before))

    assert len(files) == 3
    assert counts == [2, 2, 1]
    assert len(markers_before) == 2

    # The final CSV is still active.
    assert not Path(str(files[-1]) + ".done").exists()

    # Simulate a graceful shutdown.
    writer.close()

    markers_after = sorted(folder.glob("*.csv.done"))

    print("Markers after close:", len(markers_after))

    assert len(markers_after) == 3

    # Closing again should be harmless.
    writer.close()

    print("RESULT: PASS")
