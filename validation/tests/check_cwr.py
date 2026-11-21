
import csv
import time
from pathlib import Path
from scapy.all import Ether, IP, TCP
from cicflowmeter.flow_session import FlowSession

BASE = Path(__file__).resolve().parent.parent
OUTPUT = BASE / "results" / "cwr_probe.csv"

if OUTPUT.exists():
    OUTPUT.unlink()

session = FlowSession(
    output_mode="csv",
    output=str(OUTPUT),
)

now = time.time()

# First flow: CWR present, URG absent
# Second flow: URG present, CWR absent
for port, first_flag in [(55001, "C"), (55002, "U")]:
    for i, flags in enumerate([first_flag, "A"]):
        pkt = (
            Ether()
            / IP(src="10.10.50.10", dst="10.10.50.20")
            / TCP(sport=port, dport=80, flags=flags)
        )
        pkt.time = now + (port - 55001) + i * 0.01
        session.process(pkt)

session.flush_flows()

with OUTPUT.open(newline="", encoding="utf-8-sig") as f:
    rows = list(csv.DictReader(f))

expected = {
    55001: (1, 0),
    55002: (0, 1),
}

passed = len(rows) == 2

for row in rows:
    port = int(row["src_port"])
    cwr = int(row["cwr_flag_count"])
    urg = int(row["urg_flag_cnt"])

    print(f"Port {port}: CWR={cwr}, URG={urg}")
    passed = passed and (cwr, urg) == expected.get(port)

print("RESULT:", "PASS" if passed else "FAIL")
