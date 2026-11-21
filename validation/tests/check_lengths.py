
import csv
from collections import defaultdict
from pathlib import Path
from scapy.all import PcapReader, IP, TCP, UDP

BASE = Path(__file__).resolve().parent.parent

def flow_key(src, sport, dst, dport, protocol):
    endpoints = tuple(sorted([
        (src, int(sport)),
        (dst, int(dport))
    ]))
    return protocol, endpoints

packets = defaultdict(list)

with PcapReader(str(BASE / "samples" / "validation.pcap")) as reader:
    for pkt in reader:
        if IP not in pkt:
            continue

        if TCP in pkt:
            layer, protocol = pkt[TCP], 6
        elif UDP in pkt:
            layer, protocol = pkt[UDP], 17
        else:
            continue

        key = flow_key(
            pkt[IP].src, layer.sport,
            pkt[IP].dst, layer.dport, protocol
        )

        packets[key].append((
            pkt[IP].src,
            int(layer.sport),
            len(pkt),
            len(pkt[IP]),
            len(bytes(layer.payload))
        ))

with open(BASE / "results" / "candidate.csv", newline="", encoding="utf-8-sig") as f:
    flows = list(csv.DictReader(f))

for i, flow in enumerate(flows, 1):
    key = flow_key(
        flow["src_ip"], flow["src_port"],
        flow["dst_ip"], flow["dst_port"],
        int(flow["protocol"])
    )

    items = packets[key]
    fwd = [
        p for p in items
        if p[0] == flow["src_ip"]
        and p[1] == int(flow["src_port"])
    ]
    bwd = [p for p in items if p not in fwd]

    for direction, group, column in [
        ("FWD", fwd, "totlen_fwd_pkts"),
        ("BWD", bwd, "totlen_bwd_pkts")
    ]:
        csv_value = float(flow[column])
        full_frame = sum(p[2] for p in group)
        ip_packet = sum(p[3] for p in group)
        transport_payload = sum(p[4] for p in group)

        print(
            f"Flow {i} {direction}: "
            f"CSV={csv_value:g}, "
            f"Full-frame={full_frame}, "
            f"IP-packet={ip_packet}"
            f"Transport-payload={transport_payload}"
        )
    print("-" * 50)
