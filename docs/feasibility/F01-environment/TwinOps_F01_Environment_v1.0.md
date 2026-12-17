# F01 | Final environment inventory
Version 1.0 | 13 December 2026 | Phase 2.1

## Decision and evidence boundary
PASS (inventory only). Supersedes F01 v0.2. Evidence: owner PowerShell output, Codex assessment and Claude Code independent spot-check supplied in conversation. No direct laptop access by ChatGPT. No application workload or dependency compatibility test has passed. F02 metadata inspection may proceed; F03-F05 require a controlled memory baseline first.

## Reference environment
- Windows 11 Home Single Language, build 10.0.26300; Codex reports 26H2 and 64-bit.
- Intel i5-1135G7, 4 physical cores / 8 logical processors; 15.7 GiB visible RAM (16 GiB installed).
- Intel Iris Xe integrated GPU, driver 30.0.101.3111; WebGL and FPS untested.
- Python 3.11.9 (64-bit Store installation), Node 22.20.0, npm 10.9.3, Git 2.51.0.windows.1. Tools present, not exercised in application builds.
- Docker CLI and engine 28.4.0; Desktop 4.47.0; Compose 2.39.4-desktop.1; Linux amd64, 8 logical CPUs, 7.61 GiB visible memory. Initial connection failure resolved after engine startup. No containers or images reported by Codex.
- WSL 2.6.1.0, kernel 6.6.87.2-1, docker-desktop running under WSL2. No separate Linux distribution required now. No BIOS changes justified.
- Codex and Claude Code reported working by owner; extensions and executables detected by Codex. Specific model access and runtime API credits unverified.

## Resource findings and mitigations
- Codex observed 1.56-1.67 GiB available RAM; Claude observed 0.55 GiB. Commit limit 26.2 GiB, reported 83-88% committed (about 21.7-23.1 GiB). This is severe memory pressure; commit exceeding RAM does not prove active paging. Measure paging counters separately.
- Claude reports VS Code about 3.5 GiB, browsers/WebView about 3.8 GiB, WSL about 1.3 GiB. These process estimates may overlap shared memory. No custom .wslconfig reported; WSL default limits still apply. Docker-visible RAM is not extra physical RAM or actual usage.
- C: 51.3-52.8 GiB free; D: 97.9 GiB; E: 15.6 GiB. Claude reports partitions of one NVMe SSD. Docker disk on C:, source on E:. Recommend D: for large data only after owner approval; no relocation performed. Quote paths containing spaces.
- Run heavy workloads sequentially; close unnecessary apps, use one coding agent at a time, stop Docker Desktop when not needed and safe. No hardware purchase or paid infrastructure justified yet.
- Balanced power plan reported; record AC/battery and background load for benchmarks. Integrated GPU shares RAM. Define standard 3D scene, overlay, resolution and FPS methodology in F04.

## Independent review disposition
Accept Codex inventory, correct readiness labels to tool present/not exercised. F01 defines reference hardware, not evidence of NFR performance or scale. SRS sections 15 and 20 are section references, not requirement IDs. Accept Claude's storage, memory and lifecycle concerns; verify official lifecycle dates and exact dependencies in 2.2. BOPTEST topology and runtime estimates require F05 evidence. Local Supabase resource costs require F06; native frontend/backend with containerized Postgres and named volumes is a hypothesis, not a final architecture. Check venv creation, Git line endings/long paths, Docker startup and reproducibility in later approved experiments. No Defender exclusions or driver updates authorized.

## Approved decisions and remaining gates
D01: six human roles (platform admin, organization admin, facility manager, energy analyst, maintenance technician, viewer), restricted AI identity, isolated guest. D02: R1 core permissions/incidents, R2 advanced. Scope unchanged. F01 PASS; F02 authorized bounded inspection; F03-F08 NOT RUN. No app scaffolding, package installs, configuration changes, commits, pushes or deployment authorized. No additional spend reported.

## Controlled baseline prerequisite
Save work, close unused applications, stop Docker Desktop if no other workload needs it, retain one VS Code session and one browser. Record power state and run the following twice, about one minute apart. Proposed minimum available RAM 4 GiB before compute-heavy spikes; this is a conservative planning guardrail, not an SRS acceptance target. If lower, pause heavy work and review. Metadata-only F02 may proceed with low memory.
```powershell
Get-CimInstance Win32_PerfFormattedData_PerfOS_Memory |
  Select-Object AvailableMBytes,CommittedBytes,CommitLimit,PagesInputPersec |
  Format-List
```
Record chrome://gpu WebGL status in F04. No system settings changes needed. Ownership: explain physical vs committed memory and CLI vs engine availability.
