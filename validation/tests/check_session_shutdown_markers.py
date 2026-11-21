
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PCAP = ROOT / "validation" / "samples" / "validation.pcap"

if not PCAP.is_file():
    raise FileNotFoundError(PCAP)

env = os.environ.copy()
env["PYTHONPATH"] = str(ROOT / "vendor")
env["CICFLOW_ROTATE_RECORDS"] = "2"

with tempfile.TemporaryDirectory() as temp:
    folder = Path(temp)

    result = subprocess.run(
        [
            sys.executable,
            "-m", "cicflowmeter.sniffer",
            "-f", str(PCAP),
            "-c", str(folder / "flows.csv"),
        ],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )

    if result.returncode != 0:
        print(result.stdout)
        print(result.stderr)
        raise RuntimeError("CICFlowMeter execution failed")

    csv_files = sorted(folder.glob("flows-*.csv"))

    missing_markers = [
        f.name for f in csv_files
        if not Path(str(f) + ".done").exists()
    ]

    marker_count = len(list(folder.glob("*.csv.done")))

    print("CSV files:", len(csv_files))
    print("Completion markers:", marker_count)
    print("Missing markers:", missing_markers)

    passed = (
        len(csv_files) > 0
        and marker_count == len(csv_files)
        and not missing_markers
    )

    print("RESULT:", "PASS" if passed else "FAIL")

    if not passed:
        sys.exit(1)
