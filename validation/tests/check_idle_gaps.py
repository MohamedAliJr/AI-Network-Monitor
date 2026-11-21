
from collections import defaultdict
from pathlib import Path
from scapy.all import PcapReader, IP, TCP, UDP

pcap = Path(__file__).resolve().parent.parent / "samples" / "validation.pcap"
flows = defaultdict(list)

with PcapReader(str(pcap)) as reader:
    for pkt in reader:
        if IP not in pkt:
            continue

        if TCP in pkt:
            layer, protocol = pkt[TCP], 6
        elif UDP in pkt:
            layer, protocol = pkt[UDP], 17
        else:
            continue

        endpoints = tuple(sorted([
            (pkt[IP].src, int(layer.sport)),
            (pkt[IP].dst, int(layer.dport)),
        ]))

        flows[(protocol, endpoints)].append(float(pkt.time))

for i, (key, times) in enumerate(flows.items(), 1):
    times.sort()
    gaps = [b - a for a, b in zip(times, times[1:])]

    print(f"\nFlow {i}:")
    print(f"  Packets: {len(times)}")
    print(f"  Duration: {times[-1] - times[0]:.6f} s")
    print(f"  Maximum packet gap: {max(gaps, default=0):.6f} s")
    print(f"  Gaps > 1 second: {sum(g > 1 for g in gaps)}")
    print(f"  Gaps > 5 seconds: {sum(g > 5 for g in gaps)}")
