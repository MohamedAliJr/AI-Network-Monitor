
import csv
import os
import tempfile
from pathlib import Path

from cicflowmeter.writer import output_writer_factory

os.environ["CICFLOW_ROTATE_RECORDS"] = "2"

with tempfile.TemporaryDirectory() as temp:
    directory = Path(temp)

    writer = output_writer_factory(
        "csv",
        str(directory / "flows.csv")
    )

    for i in range(5):
        writer.write({
            "src_ip": "10.10.50.10",
            "dst_ip": "10.10.50.20",
            "flow_number": i + 1,
        })

    del writer

    files = sorted(directory.glob("flows-*.csv"))

    counts = []
    values = []

    for path in files:
        with path.open(newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))

        counts.append(len(rows))
        values.extend(
            int(row["flow_number"]) for row in rows
        )

    print("CSV files:", len(files))
    print("Records per file:", counts)
    print("Recovered records:", values)

    passed = (
        len(files) == 3
        and counts == [2, 2, 1]
        and sorted(values) == [1, 2, 3, 4, 5]
    )

    print("RESULT:", "PASS" if passed else "FAIL")
