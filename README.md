# AI Network Monitor

**A Python-based, near-real-time network flow monitoring system for a controlled VirtualBox laboratory.**

AI Network Monitor captures traffic visible to a dedicated monitoring VM, extracts bidirectional network-flow features with a customized Python CICFlowMeter, imports those features into SQLite on a Windows host, and displays them through a Streamlit dashboard.

> **Project status:** Live capture, flow extraction, CSV rotation, Windows import, monitoring health checks, a dashboard, and manual CSV cleanup are implemented and tested in the lab. **AI inference and anomaly classification are not yet integrated.** Feature compatibility with the ML training pipeline must be validated first.

## Contents

- [Architecture](#architecture)
- [Implemented features](#implemented-features)
- [Technology stack](#technology-stack)
- [Project structure](#project-structure)
- [Laboratory topology](#laboratory-topology)
- [Prerequisites](#prerequisites)
- [Installation on Windows](#installation-on-windows)
- [LAB-MONITOR configuration](#lab-monitor-configuration)
- [Daily usage](#daily-usage)
- [Streamlit dashboard](#streamlit-dashboard)
- [Data storage and CSV lifecycle](#data-storage-and-csv-lifecycle)
- [Testing and validation](#testing-and-validation)
- [Troubleshooting](#troubleshooting)
- [Limitations and roadmap](#limitations-and-roadmap)
- [Security and data handling](#security-and-data-handling)
- [Third-party code and licensing](#third-party-code-and-licensing)

## Architecture

```mermaid
flowchart TD
    A[LAB-CLIENT<br/>10.10.50.10] <-->|Lab network traffic| B[LAB-SERVER<br/>10.10.50.20]
    A -.->|Traffic visible on AI-LAB| C[LAB-MONITOR<br/>10.10.50.30]
    B -.->|Traffic visible on AI-LAB| C
    C --> D[Packet capture / PCAP workflow]
    C --> E[Customized CICFlowMeter<br/>Flow extraction]
    E --> F[Rotated CSV files<br/>Completion markers]
    F -->|SSH / SFTP| G[Windows Flow Receiver V2]
    G --> H[(SQLite: data/flows.db)]
    H --> I[Streamlit dashboard]
    H -.-> J[Future: feature compatibility<br/>and ML inference]
    J -.-> I
```

The **LAB-MONITOR** VM performs packet capture and live feature extraction. The **Windows host** imports extracted flows and serves the dashboard. The receiver and dashboard are separate processes: the dashboard **does not capture packets** and **does not itself run ML inference**.

The PCAP capture/transfer workflow is separate from the live flow-extraction pipeline. Packet visibility depends on the VirtualBox network and promiscuous-mode configuration.

## Implemented features

### Live collection

- Capture and monitor traffic visible on the `AI-LAB` internal VirtualBox network.
- Extract flow-level traffic features using a **vendored, customized Python CICFlowMeter** implementation.
- Run the live extractor as a persistent Debian `systemd` service (`ai-flow-monitor`).
- Rotate CSV output after a configurable number of flow records (`CICFLOW_ROTATE_RECORDS`, currently `1000` on the lab VM).
- Create `.csv.done` markers when a CSV is explicitly finalized on rotation or graceful shutdown.
- Maintain a separate, optional finalized-PCAP transfer workflow.

### Reliable Windows ingestion

- Retrieve new flow data from LAB-MONITOR using **SSH/SFTP and Paramiko**.
- Incrementally read **only complete CSV lines**.
- Track a separate byte-offset checkpoint for each remote CSV file.
- Store flow metadata and full extracted feature dictionaries in SQLite.
- Avoid duplicate inserts using a unique source-file/byte-offset constraint.
- Retry after SSH connection problems and handle disappeared files during scanning.
- Record the last successful receiver poll and the last observed CICFlowMeter service state.

### Streamlit dashboard

- **Overview:** total flows, unique source/destination IPs, last import time, and system-health indicators.
- **Traffic Analysis:** activity-over-time chart, protocol counts, top destination ports, and top source/destination IPs.
- **Flow Explorer:** source/destination IP filters, protocol and destination-port filters, and the latest 100 matching rows.
- **Flow Details:** inspect the complete stored `features_json` for a selected flow.
- Export the **currently displayed rows** of the filtered table as a CSV file.
- Refresh monitoring information periodically (currently every **3 seconds**).

### CSV retention

- **Dry-run by default**: `cleanup_flows.py` reports eligible files without deleting anything.
- Optional manual deletion via `--apply`, with an explicit `DELETE` confirmation.
- Default retention period: **7 days**.
- Cleanup eligibility requires a matching `.done` marker, a fully imported SQLite checkpoint, and sufficient age.
- Legacy `pilot.csv` and historical CSV files without completion markers remain protected.
- Cleanup is **not scheduled automatically**.

## Technology stack

| Component | Technology |
| --- | --- |
| Windows host | Windows 11, Python 3.13, VS Code |
| Virtualization | Oracle VirtualBox |
| LAB-CLIENT | Alpine Linux |
| LAB-SERVER | Debian Linux, HTTP service (Nginx), SSH |
| LAB-MONITOR | Debian Linux, Scapy, customized Python CICFlowMeter |
| Packet captures | PCAP workflow / packet-capture tools |
| Remote transfer | OpenSSH, Paramiko/SFTP |
| Storage | SQLite (WAL mode) |
| Dashboard | Streamlit, pandas, Altair |
| Service management | `systemd` on Debian; Task Scheduler on Windows |
| Future AI integration | Python / scikit-learn, subject to feature validation |

## Project structure

```text
AI-Network-Monitor/
├── README.md
├── dashboard.py                  # Streamlit application
├── receive_flows.py              # Incremental SSH/SFTP -> SQLite receiver
├── cleanup_flows.py              # Safe CSV retention / manual cleanup
├── transfer_pcaps.py             # Optional finalized-PCAP transfer workflow
├── requirements-monitor.txt      # Python dependencies for monitoring/extraction
├── vendor/
│   └── cicflowmeter/             # Customized third-party CICFlowMeter source
├── validation/
│   ├── tests/                    # Automated regression/validation scripts
│   ├── samples/                  # Local test PCAPs (not committed)
│   └── results/                  # Generated validation output (not committed)
├── data/
│   └── flows.db                  # Created locally; not committed
├── captures/                     # Downloaded PCAPs; not committed
├── backups/                      # Local backups; not committed
└── .venv/                        # Local Python environment; not committed
```

Some directories are created only when their associated workflow is used. Runtime data, captures, virtual environments, and backups should remain excluded from version control.

## Laboratory topology

| Machine | Lab address | Purpose |
| --- | --- | --- |
| **LAB-CLIENT** | `10.10.50.10` | Generates authorized test traffic |
| **LAB-SERVER** | `10.10.50.20` | Hosts test services such as HTTP (`80`) and SSH (`22`) |
| **LAB-MONITOR** | `10.10.50.30` | Observes lab traffic and exports flows |
| **Windows host** | N/A | Runs receiver, SQLite, and dashboard |

The VMs use an internal VirtualBox network named **`AI-LAB`**. LAB-MONITOR also has a NAT adapter for management access. In the current lab, its monitored interface is **`enp0s8`**.

For Windows-to-VM SSH management, the VirtualBox NAT port-forwarding configuration includes:

| Windows endpoint | VM endpoint | Purpose |
| --- | --- | --- |
| `127.0.0.1:2224` | LAB-MONITOR SSH port `22` | Receiver, SSH, SFTP |
| `127.0.0.1:2225` | LAB-CLIENT SSH port `22` | Convenient lab-client terminal access |

These values reflect the current **local lab configuration**, not universal defaults.

## Prerequisites

- Windows with **Python 3.13** or a compatible Python 3 installation.
- VS Code or another editor.
- VirtualBox with the three configured lab VMs.
- LAB-MONITOR's SSH server enabled and reachable through the configured NAT forwarding rule.
- A working SSH private key at `%USERPROFILE%\.ssh\ai_lab_monitor`, with the matching public key authorized for `vboxuser` on LAB-MONITOR.
- The customized CICFlowMeter source present on LAB-MONITOR (see below).
- Only use traffic that you own or are explicitly authorized to monitor.

> **Note:** The paths, IP addresses, NAT port numbers, and usernames in this README document the current development lab. Update the corresponding constants/scripts if deploying elsewhere.

## Installation on Windows

### 1. Clone the repository

```powershell
git clone https://github.com/MohamedAliJr/AI-Network-Monitor.git
cd AI-Network-Monitor
```

If you already have the repository locally, use the existing directory instead of cloning it again.

### 2. Create and activate a virtual environment

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If `py -3.13` isn't available, use a supported Python installation to create the environment.

### 3. Install dependencies

```powershell
python -m pip install -r requirements-monitor.txt
python -m pip install paramiko streamlit pandas altair
```

The existing `requirements-monitor.txt` covers the monitoring/extraction dependencies; the second command installs the Windows receiver and dashboard dependencies. **A unified, fully pinned Windows requirements file has not yet been finalized.**

### 4. Verify SSH connectivity

```powershell
ssh -i "$HOME\.ssh\ai_lab_monitor" -p 2224 vboxuser@127.0.0.1 "systemctl is-active ai-flow-monitor"
```

With LAB-MONITOR running and its flow-extraction service active, the expected output is:

```text
active
```

If the VM or service is stopped, start/check them first. The receiver uses strict SSH host-key checking; the LAB-MONITOR host key must already be trusted on the Windows account.

## LAB-MONITOR configuration

The Linux monitoring VM uses a dedicated Python environment:

```bash
source /home/vboxuser/ai-monitor-venv/bin/activate
```

Its customized CICFlowMeter source is located at:

```text
/home/vboxuser/AI-Network-Monitor/vendor/cicflowmeter/
```

The persistent live-flow service is **`ai-flow-monitor`**. The working lab's service was configured with these essential settings:

```ini
[Unit]
Description=AI Network Monitor - Live CICFlowMeter
Wants=network-online.target
After=network-online.target

[Service]
Type=simple
User=vboxuser
Group=vboxuser
WorkingDirectory=/home/vboxuser/AI-Network-Monitor
Environment=PYTHONPATH=/home/vboxuser/AI-Network-Monitor/vendor
Environment=CICFLOW_ROTATE_RECORDS=1000
ExecStart=/home/vboxuser/ai-monitor-venv/bin/python -m cicflowmeter.sniffer -i enp0s8 -c /home/vboxuser/AI-Network-Monitor/live/flows.csv
AmbientCapabilities=CAP_NET_RAW
CapabilityBoundingSet=CAP_NET_RAW
NoNewPrivileges=yes
Restart=on-failure
RestartSec=5
KillSignal=SIGINT
TimeoutStopSec=30

[Install]
WantedBy=multi-user.target
```

This is a **lab-specific configuration example**; it is **not automatically installed by cloning this repository**. It requires suitable capture permissions and an interface that actually sees the relevant traffic.

On LAB-MONITOR, inspect it as root:

```bash
systemctl status ai-flow-monitor --no-pager -l
systemctl is-enabled ai-flow-monitor
journalctl -u ai-flow-monitor -n 50 --no-pager
```

To stop or start the service deliberately (as root):

```bash
systemctl stop ai-flow-monitor
systemctl start ai-flow-monitor
```

When making changes to vendored CICFlowMeter code, stop the service gracefully, allow Windows to import any newly flushed records, back up the previous vendor files, deploy the tested updates, and restart the service. **Do not replace source files blindly while an update is being validated.**

## Daily usage

### Start monitoring

1. **Plug in the Windows laptop** if using the configured AC-power-only Task Scheduler condition.
2. Start **LAB-CLIENT**, **LAB-SERVER**, and **LAB-MONITOR** in VirtualBox.
3. Confirm that `ai-flow-monitor` started automatically on LAB-MONITOR.
4. Open **Windows Task Scheduler** → **Task Scheduler Library** → **`AI-Network-Flow-Receiver`** → **Run**.
5. Launch the dashboard from the project directory:

   ```powershell
   .\.venv\Scripts\Activate.ps1
   python -m streamlit run dashboard.py --server.address 127.0.0.1
   ```

6. Open **http://127.0.0.1:8501** if your browser does not open automatically.

The current Windows Task Scheduler task has **no automatic login trigger**. It is started manually, runs the continuous receiver, avoids multiple instances, and is configured to start only on AC power and stop when switching to battery.

The receiver is separate from VS Code: **you do not need to run `receive_flows.py` manually if the scheduled task is already running**.

### Stop monitoring

- End `AI-Network-Flow-Receiver` in Task Scheduler.
- Stop the local Streamlit process with **Ctrl+C** in its terminal.
- Shut down the lab VMs when finished. A graceful LAB-MONITOR shutdown allows `systemd` to stop the extractor and finalize outstanding flow files.

### Manual receiver mode (alternative)

Do **not** start a second continuous receiver while the scheduled task is running.

To perform a single poll for debugging:

```powershell
python .\receive_flows.py --once
```

To run continuously from a terminal instead of Task Scheduler:

```powershell
python .\receive_flows.py
```

The receiver polls approximately every **2 seconds**, subject to SSH/SFTP response time.

### Optional PCAP transfer

`transfer_pcaps.py` is a **separate** workflow for transferring **finalized** `.pcap` segments from LAB-MONITOR to Windows. It checks remote SHA-256 values and removes a remote PCAP **only after** verifying its downloaded copy. It is not required for the live CSV-to-SQLite dashboard.

```powershell
python .\transfer_pcaps.py
```

This script uses the lab-specific remote capture directory `/home/vboxuser/ai-lab-captures`. Make sure the separately configured PCAP capture service is producing finalized files there before using this command.

## Streamlit dashboard

### Overview

- Total captured flow count.
- Number of unique source and destination IP addresses.
- Age and local timestamp of the latest flow imported into SQLite.
- System health: Windows receiver's last successful poll, LAB-MONITOR health-check freshness, and CICFlowMeter's last observed `systemd` state.

Health indicators are based on periodic checks. **No recent flow** does not necessarily mean the monitor is down; an idle lab may generate no new completed flows.

### Traffic Analysis

- **Network Activity Over Time** first, with selectable history windows, missing-minute zero filling, and interactive inspection of minute-level flow counts.
- **Flows by Protocol** and **Top Destination Ports**.
- **Top Source IPs** and **Top Destination IPs**.

The timeline currently uses a limited set of recent flows and anchors its window to the latest recorded flow rather than wall-clock time. It is a useful development visualization, **not yet a complete production time-series view**.

### Flow Explorer

- Filter by source IP, destination IP, protocol, and destination port.
- Show the latest **100** matching records at a time.
- Download **only the displayed rows** as CSV (not the entire database).
- Expand **Inspect Flow Details** and select an ID to see the complete feature dictionary stored for that flow.

The dashboard reads from SQLite. It does not change the stored flow data or run the AI model.

## Data storage and CSV lifecycle

### Remote output

On LAB-MONITOR, extracted flow files are stored under:

```text
/home/vboxuser/AI-Network-Monitor/live/
├── flows-<UTC-timestamp>-<unique-id>.csv
├── flows-<UTC-timestamp>-<unique-id>.csv.done  # only when finalized
└── pilot.csv                                   # historical legacy file
```

CSV files are flushed as flow records are written. A `.done` marker is created only when the rotating writer finalizes the associated file. An active or interrupted file without a marker stays protected from deletion.

### SQLite

The Windows database is located at `data/flows.db` and includes:

| Table | Role |
| --- | --- |
| `flows` | Flow metadata and the complete `features_json` payload |
| `checkpoints` | Per-source-file byte offsets and CSV headers |
| `receiver_status` | Last successful SSH/SFTP receiver poll |
| `monitor_health` | Last retrieved CICFlowMeter service state and check time |

The receiver ingests only newline-complete records and commits flow inserts and checkpoints in the same SQLite transaction. Already-imported records are protected against duplicate insertion.

### Safe cleanup

**Inspect only (no deletion):**

```powershell
python .\cleanup_flows.py
```

**Delete eligible files after confirmation:**

```powershell
python .\cleanup_flows.py --apply
```

The `--apply` command requires typing `DELETE`. A CSV is eligible only if it has a valid `.done` marker, its complete size matches its stored SQLite checkpoint, and the seven-day retention window has elapsed. The script rechecks eligibility before deletion and removes the marker before the CSV to favor data preservation during partial failures.

> **Caution:** Cleanup's deletion behavior has been tested with simulated SFTP files and failure cases; routine deletion of aged live-lab files has not yet been end-to-end validated. Do not run `--apply` casually. CSVs created before marker support are intentionally protected.

## Testing and validation

Regression tests are stored in `validation/tests/`. Run them from the repository root with the Windows virtual environment activated.

```powershell
python -m py_compile .\dashboard.py .\receive_flows.py .\cleanup_flows.py
python .\validation\tests\check_rotation_markers.py
python .\validation\tests\check_session_shutdown_markers.py
python .\validation\tests\check_receiver_recovery.py
python .\validation\tests\check_transfer_recovery.py
python .\validation\tests\check_partial_lines.py
python .\validation\tests\check_deleted_file_handling.py
python .\validation\tests\check_cleanup_rules.py
python .\validation\tests\check_cleanup_deletion.py
```

These tests cover rotation, shutdown finalization, connection recovery, simulated interrupted transfers, incomplete CSV records, missing-file handling, cleanup rules, and simulated deletion failures. Additional offline feature-validation scripts are available in `validation/tests/`.

The supplied `validation/samples/validation.pcap` test asset is **not distributed through Git** and must be present locally for tests that need it.

Successful tests validate the paths and scenarios exercised; they **do not establish feature equivalence** with the CIC-IDS2017 dataset or production-level reliability.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Dashboard reports database missing | Start the receiver at least once, then verify `data/flows.db` exists |
| `Windows Receiver: NO RECENT POLL` | Check Task Scheduler, AC power condition, VirtualBox NAT forwarding, SSH host key, and LAB-MONITOR availability |
| LAB-MONITOR health status is stale | Confirm the receiver is running and can complete SSH/SFTP and the service-status command |
| CICFlowMeter reports `STOPPED` or `FAILED` | On LAB-MONITOR run `systemctl status ai-flow-monitor --no-pager -l` and review `journalctl` |
| Flow count is not increasing | Generate benign lab traffic, verify visibility on `enp0s8`, allow flows to finish, and inspect receiver logs |
| Charts show only one IP / port / protocol | The current sample lab traffic may contain only one value; this is not necessarily a rendering defect |
| Streamlit port `8501` is busy | Stop the previous Streamlit process or choose a different local port |
| CSV cleanup reports no eligible files | Verify `.done` markers, full checkpoints, retention age, and protected legacy files |
| Windows Task Scheduler error `0x80070002` | Verify its Python executable and script paths; quote paths containing spaces in the correct action fields |

For quick diagnostics on Windows:

```powershell
python .\receive_flows.py --once
python .\cleanup_flows.py
git status
```

Only run `receive_flows.py --once` when the scheduled continuous receiver is stopped to avoid multiple processes accessing the same ingestion state.

## Limitations and roadmap

### Current limitations

- **No live AI predictions or attack alerts yet.** The dashboard currently visualizes extracted flow records and monitoring health.
- The live extractor produces **82 CSV fields** per flow in the current lab, including flow-identification fields. The previously trained ML models expect a specific feature subset and preprocessing pipeline, **not a raw 82-field row**.
- Matching feature names alone is insufficient: feature definitions, measurement units, flow termination, missing-value handling, numeric conversions, and column order must be compared against training.
- Timeline aggregation currently uses recent data and is anchored to the latest stored flow, not necessarily the current time.
- Receiver checkpointing assumes source CSV files are not overwritten or silently reused; stronger file-identity checks are a future reliability enhancement.
- CSV deletion remains a manual, opt-in operation. No unattended cleanup task is enabled.
- The current setup is a **local research/lab prototype**, not a hardened enterprise IDS/SIEM deployment.

### Planned work

1. **Validate feature compatibility** with the CIC-IDS2017 training pipeline (including seconds vs. microseconds and exact feature order).
2. Define a reproducible feature mapping and preprocessing/inference contract.
3. Integrate the trained anomaly/attack classification model as a **separate inference component**.
4. Persist model predictions and confidence/anomaly scores in SQLite.
5. Add alerts, prediction breakdowns, and detection statistics to Streamlit.
6. Evaluate accuracy, false positives, and out-of-distribution behavior using appropriately labeled test traffic.
7. Strengthen operational logging, retention, recovery, and deployment documentation.

The AI detection project focuses on **AI-based network anomaly detection**; it does **not** require SDN, OpenFlow, or an SDN controller.

## Security and data handling

- Use only on laboratory networks or networks where monitoring is explicitly authorized.
- Do not commit SSH private keys, credentials, raw captures, SQLite databases, or sensitive flow records to GitHub.
- Keep the dashboard bound to `127.0.0.1` unless appropriate authentication and network controls are added.
- Captured flow metadata can reveal source/destination hosts, ports, activity patterns, and timestamps; treat collected data as sensitive.
- Use least-privilege service configuration where possible and avoid giving the Windows receiver root SSH access.
- Treat model predictions as **assistance for investigation**, not automatic proof that a device or user is malicious.

## Third-party code and licensing

This repository contains a **modified, vendored Python CICFlowMeter** implementation under `vendor/cicflowmeter/`, as well as dependencies maintained by their respective authors.

**Before publicly redistributing the vendored source**, verify its exact upstream repository, version, license terms, copyright notices, and attribution requirements. Preserve or add the required license and attribution files. **No license is asserted for the whole repository by this README.**

---

**Repository:** [MohamedAliJr/AI-Network-Monitor](https://github.com/MohamedAliJr/AI-Network-Monitor)

**Current milestone:** Operational lab flow-monitoring pipeline and dashboard. **Next milestone:** Validated live-to-training feature compatibility, followed by AI anomaly detection integration.
