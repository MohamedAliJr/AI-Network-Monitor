
import csv
from pathlib import Path

from scapy.all import PcapReader, IP, TCP
from cicflowmeter.flow_session import FlowSession

BASE = Path(__file__).resolve().parent.parent
PCAP = BASE / "samples" / "validation.pcap"
OUTPUT = BASE / "results" / "repeated_connections_probe.csv"

if OUTPUT.exists():
    OUTPUT.unlink()

packets = []
first_key = None

# Extract the first TCP connection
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

assert len(packets) == 10, (
    f"Expected 10 packets, found {len(packets)}"
)

# Create a second connection with the same endpoints.
# Start it 10 seconds after the first connection ends.
offset = (
    float(packets[-1].time)
    - float(packets[0].time)
    + 10.0
)

second_connection = []

for pkt in packets:
    new_pkt = pkt.copy()
    new_pkt.time = float(pkt.time) + offset
    second_connection.append(new_pkt)

session = FlowSession(
    output_mode="csv",
    output=str(OUTPUT),
)

# Process both connections without a periodic GC tick.
# This tests whether a new SYN separates connections.
for pkt in packets + second_connection:
    session.process(pkt)

print("Packets processed:", len(packets) + len(second_connection))
print("Flows in memory:", len(session.flows))

session.flush_flows()

with OUTPUT.open(newline="", encoding="utf-8-sig") as f:
    rows = list(csv.DictReader(f))

print("Exported flows:", len(rows))

for i, row in enumerate(rows, 1):
    total = (
        int(row["tot_fwd_pkts"])
        + int(row["tot_bwd_pkts"])
    )

    print(
        f"Flow {i}: "
        f"Packets={total}, "
        f"SYN={row['syn_flag_cnt']}, "
        f"FIN={row['fin_flag_cnt']}"
    )
