# Hardware and resource inventory

The inventory established a planning baseline for local engineering workloads. Figures below are rounded where greater precision does not improve the decision.

| Signal | Published result | Basis |
|---|---:|---|
| CPU capacity | 12 cores, 16 logical processors | OS-reported topology |
| RAM installed | 24 GiB | Sum of reported modules |
| RAM visible to Windows | About 23.7 GiB | OS-reported total |
| Dedicated GPU memory | 6 GiB | Driver query |
| Host system volume free | About 237 GB | Point-in-time free space |

The inventory used Windows hardware and storage metadata, targeted executable and package metadata, and GPU diagnostics. Existing tool categories include Python, Git, Node.js, CAD, embedded development, container tooling and local model tooling. Detection establishes availability for inspection. Runtime compatibility and project attribution require separate evidence.

| Planning profile | Permanent | Temporary | Peak |
|---|---:|---:|---:|
| Essential | 28 GB | 7 GB | 35 GB |
| Balanced | 40 GB | 10 GB | 50 GB |
| Extended | 60 GB | 15 GB | 75 GB |

Balanced fits the measured free space and uses the full normal 50 GB budget. The project ceiling is 80 GB including temporary usage. The physical Docker and WSL footprint, shared-dependency attribution and the incremental cost of the selected component set remain unmeasured. As a result, total ecosystem compliance is unconfirmed. GB denotes decimal gigabytes and GiB denotes binary gibibytes.
