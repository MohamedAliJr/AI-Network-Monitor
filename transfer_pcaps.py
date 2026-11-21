"""Automatically retrieve finalized AI-LAB PCAP captures from LAB-MONITOR.

Requirements: Windows Python 3, Windows OpenSSH ssh/scp available in PATH,
VirtualBox NAT port forward 127.0.0.1:2224 -> LAB-MONITOR port 22,
and passwordless authentication using ~/.ssh/ai_lab_monitor.

Only .pcap files finalized by LAB-MONITOR are processed. Each file is verified
against the remote SHA-256 digest before the remote file is deleted.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
import re
import subprocess
import time

HOST = "vboxuser@127.0.0.1"
PORT = "2224"
KEY = Path.home() / ".ssh" / "ai_lab_monitor"
REMOTE_DIR = "/home/vboxuser/ai-lab-captures"
CAPTURE_DIR = Path(__file__).resolve().parent / "captures"
INTERVAL_SECONDS = 5
FILE_PATTERN = re.compile(r"^traffic-\d{8}-\d{6}\.pcap$")

SSH = ["ssh", "-i", str(KEY), "-o", "BatchMode=yes",
        "-o", "ConnectTimeout=5", "-p", PORT, HOST]
SCP = ["scp", "-i", str(KEY), "-o", "BatchMode=yes",
        "-o", "ConnectTimeout=5", "-P", PORT]


def log(message: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {message}", flush=True)


def remote(command: str) -> str:
    return subprocess.run(
        SSH + [command], check=True, text=True, capture_output=True
    ).stdout.strip()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def remote_digest(name: str) -> str:
    # Names are validated against FILE_PATTERN before this function is called.
    result = remote(f"sha256sum -- {REMOTE_DIR}/{name}")
    digest = result.split()[0]
    if not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise RuntimeError(f"Unexpected SHA-256 output for {name}")
    return digest


def process_file(name: str) -> None:
    expected_hash = remote_digest(name)
    destination = CAPTURE_DIR / name
    temporary = CAPTURE_DIR / f"{name}.downloading"

    if destination.exists():
        if sha256_file(destination) != expected_hash:
            raise RuntimeError(f"Filename conflict: {name}; keeping both copies safe")
        log(f"Already downloaded and verified: {name}")
    else:
        subprocess.run(
            SCP + [f"{HOST}:{REMOTE_DIR}/{name}", str(temporary)], check=True
        )
        if sha256_file(temporary) != expected_hash:
            temporary.unlink(missing_ok=True)
            raise RuntimeError(f"Checksum mismatch for {name}; remote copy retained")
        temporary.replace(destination)
        log(f"Transferred and verified: {name} ({destination.stat().st_size} bytes)")

    # Remove only after verifying the Windows copy. Completed files are no
    # longer being written by tcpdump, so the checksum is stable.
    remote(f"rm -- {REMOTE_DIR}/{name}")


def poll_once() -> None:
    filenames = remote(
        f"find {REMOTE_DIR} -maxdepth 1 -type f "
        "-name 'traffic-*.pcap' -printf '%f\\n' | sort"
    )
    for name in filenames.splitlines():
        if not FILE_PATTERN.fullmatch(name):
            continue
        try:
            process_file(name)
        except (OSError, RuntimeError, subprocess.CalledProcessError) as error:
            log(f"ERROR processing {name}: {error}")


def main() -> None:
    CAPTURE_DIR.mkdir(parents=True, exist_ok=True)
    log(f"Receiving PCAP files in {CAPTURE_DIR}")
    log("Monitoring LAB-MONITOR every 5 seconds; Ctrl+C stops the receiver.")
    try:
        while True:
            try:
                poll_once()
            except (OSError, subprocess.CalledProcessError) as error:
                log(f"Cannot list remote PCAPs: {error}")
            time.sleep(INTERVAL_SECONDS)
    except KeyboardInterrupt:
        log("Receiver stopped.")


if __name__ == "__main__":
    main()
