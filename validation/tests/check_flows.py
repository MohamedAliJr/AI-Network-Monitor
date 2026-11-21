
import csv
from collections import defaultdict
from pathlib import Path

from scapy.all import IP, TCP, UDP, PcapReader

BASE = Path(__file__).resolve().parent.parent
PCAP = BASE / "samples" / "validation.pcap"
CSV = BASE / "results" / "candidate.csv"


def flow_key(src_ip, src_port, dst_ip, dst_port, protocol):
    endpoints = tuple(sorted([
        (src_ip, int(src_port)),
        (dst_ip, int(dst_port)),
    ]))
    return int(protocol), endpoints


# Read packets directly from the PCAP
packets_by_flow = defaultdict(list)

with PcapReader(str(PCAP)) as reader:
    for packet in reader:
        if IP not in packet:
            continue

        ip = packet[IP]

        if TCP in packet:
            transport = packet[TCP]
            protocol = 6
        elif UDP in packet:
            transport = packet[UDP]
            protocol = 17
        else:
            continue

        key = flow_key(
            ip.src, transport.sport,
            ip.dst, transport.dport,
            protocol
        )

        packets_by_flow[key].append((
            float(packet.time),
            ip.src,
            int(transport.sport)
        ))

# Read CICFlowMeter output
with CSV.open(newline="", encoding="utf-8-sig") as file:
    flows = list(csv.DictReader(file))

print(f"CSV flows: {len(flows)}")
print(f"PCAP endpoint groups: {len(packets_by_flow)}")
print("-" * 65)

for i, flow in enumerate(flows, 1):
    key = flow_key(
        flow["src_ip"], flow["src_port"],
        flow["dst_ip"], flow["dst_port"],
        flow["protocol"]
    )

    packets = packets_by_flow.get(key, [])

    forward = sum(
        1 for _, src, port in packets
        if src == flow["src_ip"]
        and port == int(flow["src_port"])
    )
    backward = len(packets) - forward

    duration = (
        max(p[0] for p in packets) - min(p[0] for p in packets)
        if packets else 0
    )

    print(f"Flow {i}: Port {flow['dst_port']}")
    print(
        f"  Forward packets: "
        f"PCAP={forward}, CSV={flow['tot_fwd_pkts']}"
    )
    print(
        f"  Backward packets: "
        f"PCAP={backward}, CSV={flow['tot_bwd_pkts']}"
    )
    print(
        f"  Duration (seconds): "
        f"PCAP={duration:.6f}, "
        f"CSV={float(flow['flow_duration']):.6f}"
    )
    print("-" * 65)
