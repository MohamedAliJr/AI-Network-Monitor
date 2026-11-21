
import csv
from pathlib import Path
from scapy.all import Ether, IP, UDP, Raw
from cicflowmeter.flow_session import FlowSession

BASE = Path(__file__).resolve().parent.parent
OUTPUT = BASE / "results" / "max_duration_probe.csv"

if OUTPUT.exists():
    OUTPUT.unlink()

session = FlowSession(
    output_mode="csv",
    output=str(OUTPUT),
)

base_time = 1700000000.0


def make_packet(offset):
    packet = (
        Ether()
        / IP(src="10.10.50.10", dst="10.10.50.20")
        / UDP(sport=53000, dport=9999)
        / Raw(load=b"hello")
    )
    packet.time = base_time + offset
    return packet


# First flow: duration reaches 91 seconds.
# Packet gaps remain below the 240-second
# inactivity timeout.
for offset in [0, 45, 91]:
    session.process(make_packet(offset))

before = len(session.flows)

# Simulate a garbage-collection check.
session.garbage_collect(base_time + 91)

after = len(session.flows)

# More packets arrive using the same endpoints.
for offset in [92, 92.01]:
    session.process(make_packet(offset))

session.flush_flows()

with OUTPUT.open(
    newline="", encoding="utf-8-sig"
) as file:
    rows = list(csv.DictReader(file))

counts = [
    int(row["tot_fwd_pkts"]) + int(row["tot_bwd_pkts"])
    for row in rows
]

print("Flows before GC:", before)
print("Flows after GC:", after)
print("Exported flow records:", len(rows))

for i, count in enumerate(counts, 1):
    print(f"Flow {i}: Packets={count}")

passed = (
    before == 1
    and after == 0
    and counts == [3, 2]
)

print("RESULT:", "PASS" if passed else "FAIL")
