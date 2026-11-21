
import csv
import time
from pathlib import Path

from scapy.all import Ether, IP, UDP, Raw

import cicflowmeter.flow_session as flow_module
from cicflowmeter.flow_session import FlowSession
from cicflowmeter.sniffer import _start_periodic_gc

BASE = Path(__file__).resolve().parent.parent
OUTPUT = BASE / "results" / "udp_probe.csv"

if OUTPUT.exists():
    OUTPUT.unlink()

# Test-only timeout
flow_module.EXPIRED_UPDATE = 1.0

now = time.time()

# Two forward packets and one backward packet
packets = [
    Ether()
    / IP(src="10.10.50.10", dst="10.10.50.20")
    / UDP(sport=53000, dport=9999)
    / Raw(load=b"hello"),

    Ether()
    / IP(src="10.10.50.20", dst="10.10.50.10")
    / UDP(sport=9999, dport=53000)
    / Raw(load=b"reply"),

    Ether()
    / IP(src="10.10.50.10", dst="10.10.50.20")
    / UDP(sport=53000, dport=9999)
    / Raw(load=b"world"),
]

for i, packet in enumerate(packets):
    packet.time = now + i * 0.05

session = FlowSession(
    output_mode="csv",
    output=str(OUTPUT),
)

for packet in packets:
    session.process(packet)

print("Packets processed:", len(packets))
print("Flows before timeout:", len(session.flows))

# Verify automatic expiration without new packets
_start_periodic_gc(session, interval=0.2)

try:
    time.sleep(1.6)
    with session._lock:
        remaining = len(session.flows)

    print("Flows after timeout:", remaining)

finally:
    session._gc_stop.set()
    session._gc_thread.join(timeout=2.0)

session.flush_flows()

with OUTPUT.open(
    newline="", encoding="utf-8-sig"
) as file:
    rows = list(csv.DictReader(file))

print("Exported flows:", len(rows))

for row in rows:
    print("Protocol:", row["protocol"])
    print("Forward packets:", row["tot_fwd_pkts"])
    print("Backward packets:", row["tot_bwd_pkts"])
    print("Forward bytes:", row["totlen_fwd_pkts"])
    print("Backward bytes:", row["totlen_bwd_pkts"])
