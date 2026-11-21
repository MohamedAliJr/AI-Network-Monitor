
import csv
import threading
import time
from pathlib import Path

from scapy.all import Ether, IP, UDP, Raw

import cicflowmeter.flow_session as flow_module
from cicflowmeter.flow_session import FlowSession
from cicflowmeter.sniffer import _start_periodic_gc

BASE = Path(__file__).resolve().parent.parent
OUTPUT = BASE / "results" / "concurrency_probe.csv"

if OUTPUT.exists():
    OUTPUT.unlink()

# Test-only timeout
flow_module.EXPIRED_UPDATE = 0.2

FLOW_COUNT = 20
PACKETS_PER_FLOW = 20

session = FlowSession(
    output_mode="csv",
    output=str(OUTPUT),
)

errors = []


def process_packets():
    try:
        for flow_id in range(FLOW_COUNT):
            source_port = 53000 + flow_id

            for i in range(PACKETS_PER_FLOW):
                if i % 2 == 0:
                    src, dst = "10.10.50.10", "10.10.50.20"
                    sport, dport = source_port, 9999
                    payload = b"hello"
                else:
                    src, dst = "10.10.50.20", "10.10.50.10"
                    sport, dport = 9999, source_port
                    payload = b"reply"

                packet = (
                    Ether()
                    / IP(src=src, dst=dst)
                    / UDP(sport=sport, dport=dport)
                    / Raw(load=payload)
                )

                packet.time = time.time()
                session.process(packet)

                if i % 4 == 0:
                    time.sleep(0.001)

    except Exception as exc:
        errors.append(repr(exc))


# Start periodic garbage collection
_start_periodic_gc(session, interval=0.01)

try:
    # Process packets in a separate thread
    producer = threading.Thread(target=process_packets)
    producer.start()
    producer.join()

    # Let inactive flows expire automatically
    time.sleep(0.5)

    with session._lock:
        remaining = len(session.flows)

finally:
    session._gc_stop.set()
    session._gc_thread.join(timeout=2.0)

# Export anything still remaining
session.flush_flows()

with OUTPUT.open(newline="", encoding="utf-8-sig") as file:
    rows = list(csv.DictReader(file))

total_packets = sum(
    int(r["tot_fwd_pkts"]) + int(r["tot_bwd_pkts"])
    for r in rows
)

total_bytes = sum(
    int(r["totlen_fwd_pkts"]) + int(r["totlen_bwd_pkts"])
    for r in rows
)

expected_packets = FLOW_COUNT * PACKETS_PER_FLOW
expected_bytes = expected_packets * 5

print("Worker errors:", errors or "None")
print("Expected packets:", expected_packets)
print("Actual packets:", total_packets)
print("Expected payload bytes:", expected_bytes)
print("Actual payload bytes:", total_bytes)
print("Exported flow records:", len(rows))
print("Flows remaining after timeout:", remaining)

passed = (
    not errors
    and total_packets == expected_packets
    and total_bytes == expected_bytes
    and remaining == 0
)

print("RESULT:", "PASS" if passed else "FAIL")
