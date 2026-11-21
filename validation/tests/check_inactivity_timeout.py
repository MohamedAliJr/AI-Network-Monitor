
import time
from pathlib import Path

from scapy.all import PcapReader, IP, TCP
from cicflowmeter.flow_session import FlowSession
from cicflowmeter.sniffer import _start_periodic_gc
import cicflowmeter.flow_session as flow_session_module

# Test-only timeout; does not modify constants.py
flow_session_module.EXPIRED_UPDATE = 1.0

BASE = Path(__file__).resolve().parent.parent
PCAP = BASE / "samples" / "validation.pcap"
OUTPUT = BASE / "results" / "inactivity_timeout_probe.csv"

if OUTPUT.exists():
    OUTPUT.unlink()

# Extract the first TCP connection
packets = []
first_key = None

with PcapReader(str(PCAP)) as reader:
    for pkt in reader:
        if IP not in pkt or TCP not in pkt:
            continue

        tcp = pkt[TCP]
        key = frozenset([
            (pkt[IP].src, int(tcp.sport)),
            (pkt[IP].dst, int(tcp.dport)),
        ])

        if first_key is None:
            first_key = key

        if key == first_key:
            packets.append(pkt.copy())

# Keep only the first 3 packets of the connection.
# This simulates a TCP connection that stops without FIN.
packets = packets[:3]
# Rebase original packet timestamps to the current time
# while preserving the original inter-packet intervals.
original_start = float(packets[0].time)
current_start = time.time()

for pkt in packets:
    pkt.time = current_start + (
        float(pkt.time) - original_start
    )

session = FlowSession(
    output_mode="csv",
    output=str(OUTPUT),
)

for pkt in packets:
    session.process(pkt)

print("Packets processed:", len(packets))
print("FIN packets:", sum("F" in p[TCP].flags for p in packets))
print("Flows in memory before timer:", len(session.flows))

# Start periodic GC after all packets have arrived.
_start_periodic_gc(session, interval=0.2)

try:
    time.sleep(1.6)

    with session._lock:
        remaining = len(session.flows)

    print("Flows in memory after timer:", remaining)

finally:
    session._gc_stop.set()
    session._gc_thread.join(timeout=2.0)

session.flush_flows()
print("Test completed.")
