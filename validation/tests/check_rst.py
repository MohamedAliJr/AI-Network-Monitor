
import csv
from pathlib import Path

from scapy.all import PcapReader, IP, TCP
from cicflowmeter.flow_session import FlowSession

BASE = Path(__file__).resolve().parent.parent
PCAP = BASE / "samples" / "validation.pcap"
OUTPUT = BASE / "results" / "rst_probe.csv"

if OUTPUT.exists():
    OUTPUT.unlink()

packets = []
first_key = None

# Extract the first three packets of one TCP connection
with PcapReader(str(PCAP)) as reader:
    for pkt in reader:
        if IP not in pkt or TCP not in pkt:
            continue

        key = frozenset([
            (pkt[IP].src, int(pkt[TCP].sport)),
            (pkt[IP].dst, int(pkt[TCP].dport)),
        ])

        if first_key is None:
            first_key = key

        if key == first_key:
            packets.append(pkt.copy())

            if len(packets) == 3:
                break

assert len(packets) == 3, "Not enough TCP packets"

# Simulate a reset on the third packet.
# No packets are transmitted over the network.
packets[-1][TCP].flags = "RA"

session = FlowSession(
    output_mode="csv",
    output=str(OUTPUT),
)

for packet in packets:
    session.process(packet)

print("Packets processed:", len(packets))
print("Flows in memory before final flush:", len(session.flows))

# Close the output writer and flush any remaining flows
session.flush_flows()

with OUTPUT.open(newline="", encoding="utf-8-sig") as f:
    rows = list(csv.DictReader(f))

print("Exported flows:", len(rows))

for row in rows:
    total = int(row["tot_fwd_pkts"]) + int(row["tot_bwd_pkts"])

    print("Total packets:", total)
    print("RST flags:", row["rst_flag_cnt"])
