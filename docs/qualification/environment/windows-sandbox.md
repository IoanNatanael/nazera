# Windows Sandbox qualification

**Q0 PASS for the synthetic environment.** Two fresh Windows Sandbox sessions ran sequentially, with 6144 MB configured per session. Both used disabled networking, clipboard, printer, audio, video and vGPU redirection. Protected Client was enabled. Inputs were read-only and the only writable host mapping was an empty per-role evidence directory. The guest used a separate synthetic profile and a filtered environment. An existing Python 3.13.3 runtime was staged offline and its file hashes were checked in both guests.

| Control | Result |
|---|---|
| Positive input and output controls | The guest verified the pinned snapshot digest and wrote a bounded receipt to its dedicated evidence directory. |
| Negative input and host access controls | The write to the input mapping was rejected. A synthetic marker outside the mappings was absent from the guest. |
| Network isolation | The host CLI reported no network. The guest observed no default IPv4 or IPv6 route and no non-loopback address. A parent and child exchanged a fixed message on loopback. |
| Process environment | The allowlist was verified in the parent and child. An invalid role was rejected. |
| Independent teardown | The host stopped each owned session by its ID and verified removal of the session and VM worker process. |

Clipboard and device redirection were verified in configuration. Clipboard contents were outside the probe scope. No external endpoint was contacted. The first bootstrap was denied by guest script execution policy. The next guest reached the input controls and timed out during the network query. The successful bootstrap used the verified offline Python runtime with native Windows network observations. The script policy remained in effect.

| Measurement | W1 | W2 environment fixture |
|---|---:|---:|
| Host-side VM working set, sampled peak | 2.11 GiB | 2.09 GiB |
| Host free-space decrease, sampled maximum | 319.31 MB | 148.53 MB |
| Independent stop and confirmation | 1.871 s | 1.719 s |

The host disk figures are changes in free space for the whole volume, which can include unrelated activity. The measurement did not attribute the physical cost of the Sandbox base image. The W2 column concerns the common environment fixture and supplies no W2 product qualification result.
