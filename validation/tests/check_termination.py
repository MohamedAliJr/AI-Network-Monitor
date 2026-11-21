
import csv
from pathlib import Path

from scapy.all import PcapReader
from cicflowmeter.flow_session import FlowSession

BASE = Path(__file__).resolve().parent.parent
PCAP = BASE / "samples" / "validation.pcap"
OUTPUT = BASE / "results" / "termination_probe.csv"

if OUTPUT.exists():
    OUTPUT.unlink()


def count_exported():
    if not OUTPUT.exists():
        return 0

    with OUTPUT.open(newline="", encoding="utf-8") as f:
        return len(list(csv.DictReader(f)))


session = FlowSession(
    output_mode="csv",
    output=str(OUTPUT),
)

# Simulate packets arriving continuously,
# without telling CICFlowMeter that capture has ended.
with PcapReader(str(PCAP)) as reader:
    for packet in reader:
        session.process(packet)
        last_packet_time = packet.time

print("Before final flush:")
print("Exported flows:", count_exported())
print("Flows still in memory:", len(session.flows))

# Simulate the periodic garbage collector
# running two seconds after the last packet.
session.garbage_collect(float(last_packet_time) + 2.0)

print("\nAfter simulated 2-second wait:")
print("Exported flows:", count_exported())
print("Flows still in memory:", len(session.flows))

# Simulate the end of an offline capture.
session.flush_flows()

print("\nAfter final flush:")
print("Exported flows:", count_exported())
