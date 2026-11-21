
import csv
from collections import Counter, defaultdict
from pathlib import Path

from scapy.all import PcapReader, IP, TCP

BASE = Path(__file__).resolve().parent.parent

FLAGS = {
    "FIN": ("F", "fin_flag_cnt"),
    "SYN": ("S", "syn_flag_cnt"),
    "RST": ("R", "rst_flag_cnt"),
    "PSH": ("P", "psh_flag_cnt"),
    "ACK": ("A", "ack_flag_cnt"),
    "URG": ("U", "urg_flag_cnt"),
    "ECE": ("E", "ece_flag_cnt"),
    "CWR": ("C", "cwr_flag_count"),
}


def flow_key(src, sport, dst, dport, protocol):
    endpoints = tuple(sorted([
        (src, int(sport)),
        (dst, int(dport)),
    ]))
    return int(protocol), endpoints


packet_flags = defaultdict(Counter)

with PcapReader(str(BASE / "samples" / "validation.pcap")) as reader:
    for pkt in reader:
        if IP not in pkt or TCP not in pkt:
            continue

        ip = pkt[IP]
        tcp = pkt[TCP]

        key = flow_key(
            ip.src, tcp.sport,
            ip.dst, tcp.dport, 6
        )

        for name, (flag, _) in FLAGS.items():
            if flag in tcp.flags:
                packet_flags[key][name] += 1


with (BASE / "results" / "candidate.csv").open(
    newline="", encoding="utf-8-sig"
) as file:
    flows = list(csv.DictReader(file))

for i, flow in enumerate(flows, 1):
    if int(flow["protocol"]) != 6:
        continue

    key = flow_key(
        flow["src_ip"], flow["src_port"],
        flow["dst_ip"], flow["dst_port"],
        flow["protocol"]
    )

    print(f"\nFlow {i} | Port {flow['dst_port']}")

    for name, (_, column) in FLAGS.items():
        expected = packet_flags[key][name]
        actual = int(float(flow[column]))

        status = "PASS" if expected == actual else "MISMATCH"

        print(
            f"{name}: PCAP={expected}, "
            f"CSV={actual} [{status}]"
        )
