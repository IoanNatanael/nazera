# NZ420 | Native bounded metadata envelope

**PASS for the five measured fixture shapes. Live use HOLD.** All 50 fresh STOP requests persisted and met the tentative 1,000 ms engineering target. Maximum 949.4881 ms on D C1. Five idle and five contended per shape, including ten expected capacity rejections. No unexpected denial, busy outcome, ambiguity, retry, adjustment or resource stop.

| Shape | Roots | Chats | Messages | UTF-8 bytes | Canonical before | Proposed | Stored | Revision |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| P primary | 1 | 1 | 256 | 4194304 | 4235120 | 4235120 | 4235120 | 256 to 257 |
| D dense | 1 | 16 | 4096 | 4194304 | 4812154 | 4812154 | 4812154 | 256 to 257 |
| M mixed | 32 | 16 | 4096 | 1552249 | 4812153 | 4812154 | 4812154 | 999 to 1000 |
| A aggregate | 32 | 16 | 4000 | 4194304 | 4812153 | 4812154 | 4812154 | 999 to 1000 |
| R rejected | 32 | 16 | 4096 | 1552250 | 4812154 | 4812155 | 4812154 | 999 retained |

## STOP totals (ms) and sampled resources

| Shape | Idle median | Idle max | Contended median | Contended max | Peak memory B | Peak scratch B |
|---|---|---|---|---|---|---|
| P | 102.1702 | 113.0828 | 187.7077 | 193.6881 | 43384832 | 4462265 |
| D | 260.6344 | 268.2043 | 516.1869 | 949.4881 | 47951872 | 6132607 |
| M | 253.7441 | 291.8317 | 493.8371 | 792.2044 | 47022080 | 2564991 |
| A | 276.5907 | 298.8812 | 552.948 | 577.9875 | 47894528 | 5985977 |
| R | 314.929 | 429.5137 | 481.6641 | 519.1526 | 47751168 | 2560718 |

Elapsed through last child 162.795 s including smoke. All 51 children exited zero and left empty scratch directories.

## Source and setup

27 December 2026. New authorization after [NZ417](NZ417-NATIVE-BOUNDED-METADATA-ENVELOPE.md) stopped before any measured request. No prior effect replayed. Report parent bf53989e9cd8f0197b6567483ba4bf3980e60bb5 adds only NZ417 blob 6d908ef06640c1232a202fe11ab3f67027c7bd14 to NZ411 e156ea2dc5265935f2af4467dc170b8834523b6a, tree b27c0b2ea17e60ed94e6e73c18b1526766367d96. Fresh candidate/nz420-native-bounded-envelope-corrected-driver worktree. Before and after testing, clean parent and 270/270 raw Git blob matches plus NZ417. Only this record added. [NZ408 policy](NZ408-BOUNDED-PROJECT-METADATA-POLICY.md) and [NZ406 timing protocol](NZ406-STOP-PERSISTENCE-4MIB.md) apply.

| Source | Git blob |
|---|---|
| security_state.py | 8b301a204de10fe54265f380cbfb390ccd92780b |
| project_native_transaction_owner.py | 4e327f32b1645d100859ac8d341577aaeb4f9d8d |
| project_scope.py | 0fe86aebfed13249337caf56d4385e40f1ca17f4 |
| profile_guard.py | 4d9a34580383ef264a0a79c5c3efda6d6474be8b |
| tests/test_project_metadata_bounds.py | 6c4eb96db1bc4b33562155f050215b2ee6a8eeea |
| tests/test_project_metadata_integrity.py | cee1f6657a01b98ac1e56b2ad94626a7deca3aa8 |
| tests/test_project_native_transaction_owner.py | c1c94b39071cdc5b18d3c537942bb6eb6fc77e68 |
| execution_authority.py | 6bed9a0ad6373692b4f83bd1517553164c416527 |
| security_control.py | f659ed43f8a3d07dff27966860f703106326d029 |
| stop_signal.py | 00a61daab3bd85dfe53572ec146e9d4b692fec0d |

The external NZ417 trial changed only baseline setup and the setup-only exit. The supervisor replaced the legacy suite slot with one smoke. Windows 10.0.26300.10253, CPython 3.13.3 AMD64 -I -B -u, SQLite 3.49.1. Serial disposable children with user-only staging ACL and fresh TEMP, TMP, TMPDIR, USERPROFILE, LOCALAPPDATA, APPDATA and RSA_DATA isolation. Polling about every 45 ms with stops at 550 s overall, 480 MiB child or 800 MiB scratch within 600 s / 512 MiB / 1 GiB. Maximum sampled peak working set or private bytes and temporary file sizes exclude supervisor overhead and can miss transient peaks.

BoundsTests.BoundedFixture captures its ledger before registering a pin. Native bounded_temporary_fixture already owns a PROJECT_METADATA_BOUNDS_V1 pin when yielded. Kept that exact pin and both Windows locks. Under component enable, must_exist, 100 ms timeout, foreign keys on and checked BEGIN IMMEDIATE, compared the classic catalog, stopped=0, independent reference_v1, host ledger and reserved baseline. Independently serialized schema 1 bytes matched the reserved and on-disk anchor. Rolled back, checked cleared reservation, closed and rechecked bytes before issuing one synthetic approval. Used lease.enable_integrity and checked single consumption, same healthy pin, identity and mode 2 before the first external protected reader. Confirmed independent empty metadata oracle, exact schema 2 pair and anchor, same ledger and stopped=0.

**Single setup smoke PASS** with 2,206 canonical bytes, zero projects, conversations and messages, exit 0 in 0.373 s, sampled 34,336,768 memory and 53,339 scratch bytes, no residue. No STOP. Each campaign child repeated setup on a new fixture.

**Suites separate.** NZ417 records historical NZ381 Windows 17/17 only. No rerun or aggregation. NZ411 BoundsTests was not run. Its POSIX fixture indexes handles by raw path and uses fstat and close on lock-file descriptors. Windows profile_guard keys by normcase and owns kernel mutex handles. Used the independent oracle without adapting the suite or product.

## Admission and verification

Created projects and conversations through NativeFixtureStore with original synthetic Roots. Seeded message rows, draft and revision through a protected metadata HostConnection with verified commit. Each measured edit used actual Store.save_draft CAS on the first created conversation, replacing the draft with identical text. One version row throughout. The independent NZ411 oracle counted exact typed canonical bytes, UTF-8 bytes and ordered rows on both SQL and a separate row model. The model predicted the revision change and digest before the edit.

P and D use ProjectFixture01 and root a. P has Chat with 256 messages of 16,384 ASCII x each and empty draft. D has Chat0 through Chat15 with 256 messages of 1,020 x and a 1,024-byte d draft each. Multi-project fixtures have P0 through P31 on r00 through r31, one Chat per project for the first 16, remaining roots empty. A has 250 messages of 1,048 bytes and a 144-byte draft per conversation. Replaced the first 10,169 x bytes of Chat0 messages with double quotes to meet canonical framing. M and R each have 256 messages per conversation, each starting with 46 repetitions of double quote, backslash, U+0219 and U+1F600, then ASCII x padding distributed evenly with remainder in creation order. Drafts are 512 d bytes each. M adds 36,729 padding bytes and R adds 36,730. Counts are simultaneous per fixture. A trades rows for payload within the canonical cap.

I starts STOP after Store returns. C starts the worker inside the metadata reservation just before admission traversal. The worker sets the independent process latch, writes the exclusive sticky marker with flush and fsync, signals the metadata thread and connects to the ledger. Checked request before traversal and connect completion after commit initiation or capacity detection. Actual lock wait is unknown. The native fixture has no bound metadata STOP latch. No binding was injected. Metadata Store timeout 100 ms, seed and ledger 3,000 ms, foreign keys on.

For R, required capacity exception and sanitized LIMIT without metadata commit or anchor publication. Store rollback includes a protected reference read. Under ledger reservation before STOP mutation, waited for Store completion and independently verified the old pair, exact prior anchor bytes, all logical metadata rows including revisions, oracle, ledger and stopped=0. Proof includes that wait. A successful ledger STOP subsequently changes the ledger and anchor.

Checked initially clear event and absent marker, STOP_REQUESTED with persistence unconfirmed, set event and exact sticky STOP plus LF. The ledger writer checked its expected pair and prior anchor, ran SecurityControl.emergency_stop with no pending items and committed with protected reference readback. A separate fresh reader after both writers confirmed stopped=1, changed ledger, independently expected metadata digest, exact rows, anchor bytes, foreign keys and healthy lease.

Milliseconds from perf_counter_ns. Total runs from latch call through verified ledger commit including marker, contention and any rejection proof. Setup, initial scheduling, ledger close and subsequent independent verification are outside the NZ406 clock. Store includes admission precheck and commit or rejection. Guard is metadata digest inside metadata commit. Commit includes anchor publication, SQLite commit and nested readback. On rejection Readback covers the rollback check and dashes denote absent stages. Ledger starts after marker and includes verified commit. Nested and concurrent columns must not be summed. Timing wrappers forwarded the original calls.

### Store and metadata (ms)

| Run | Store | Precheck | Guard | Anchor | SQL | Readback | Commit |
|---|---|---|---|---|---|---|---|
| P I1 | 115.9879 | 13.6291 | 12.7257 | 5.0238 | 3.7502 | 37.5362 | 61.7187 |
| P C1 | 159.6941 | 17.1108 | 12.8279 | 5.5291 | 5.2401 | 70.4483 | 97.7179 |
| P C2 | 157.4782 | 17.72 | 14.2268 | 10.4511 | 3.8007 | 63.0574 | 95.5182 |
| P I2 | 116.8134 | 13.5151 | 12.5426 | 4.53 | 3.791 | 40.1108 | 63.5809 |
| P I3 | 120.0777 | 13.2105 | 12.2374 | 5.0679 | 4.3705 | 40.7321 | 65.0332 |
| P C3 | 155.8828 | 15.6564 | 12.4613 | 5.409 | 3.5675 | 70.8638 | 96.5293 |
| P C4 | 164.5131 | 17.8018 | 21.9651 | 3.6424 | 3.7461 | 66.1926 | 100.0612 |
| P I4 | 118.3094 | 13.5038 | 13.283 | 3.6719 | 3.2903 | 42.3642 | 65.4781 |
| P I5 | 116.2497 | 13.5096 | 13.1708 | 4.0303 | 3.8495 | 41.9063 | 65.7557 |
| P C5 | 160.7825 | 15.472 | 13.1274 | 9.782 | 3.5188 | 71.6435 | 101.0968 |
| D I1 | 308.4873 | 41.3328 | 41.0736 | 4.3245 | 4.574 | 102.2727 | 155.3805 |
| D C1 | 457.634 | 43.638 | 41.4943 | 5.536 | 4.9485 | 242.51 | 297.3489 |
| D C2 | 471.3708 | 47.4717 | 41.5429 | 5.831 | 3.4549 | 243.7828 | 298.6194 |
| D I2 | 330.1633 | 47.7792 | 41.2592 | 5.3819 | 3.7781 | 110.7149 | 164.8031 |
| D I3 | 335.6883 | 47.048 | 43.8861 | 4.637 | 3.6794 | 116.9609 | 173.0102 |
| D C3 | 455.5066 | 43.8496 | 41.3788 | 5.4432 | 4.283 | 230.2512 | 284.5554 |
| D C4 | 471.1152 | 50.0586 | 42.0863 | 5.0387 | 3.9902 | 243.3066 | 297.4674 |
| D I4 | 315.7048 | 41.1942 | 43.659 | 4.7808 | 3.6094 | 104.1075 | 159.1749 |
| D I5 | 332.6118 | 49.0295 | 41.704 | 4.7368 | 3.9612 | 115.8184 | 169.2754 |
| D C5 | 454.2344 | 42.4812 | 41.7639 | 4.5451 | 4.5635 | 238.9944 | 293.3153 |
| M I1 | 302.602 | 40.7405 | 43.0064 | 7.1365 | 3.4733 | 100.259 | 156.7444 |
| M C1 | 450.1827 | 42.3518 | 39.3413 | 4.608 | 3.9257 | 248.9907 | 299.8297 |
| M C2 | 750.8265 | 40.8989 | 39.2105 | 4.3575 | 3.8879 | 203.332 | 254.3029 |
| M I2 | 291.1448 | 37.2903 | 38.1901 | 7.2365 | 4.206 | 100.221 | 152.5659 |
| M I3 | 290.0431 | 39.7934 | 38.6087 | 9.4218 | 4.0456 | 93.6717 | 148.6398 |
| M C3 | 401.7339 | 40.8268 | 37.6059 | 5.193 | 4.5364 | 206.5583 | 257.5289 |
| M C4 | 407.3934 | 42.0714 | 39.4496 | 4.7519 | 3.9029 | 203.9209 | 255.4942 |
| M I4 | 299.6608 | 38.0306 | 38.7532 | 12.934 | 5.2321 | 98.1513 | 157.8373 |
| M I5 | 300.5774 | 37.9878 | 38.3587 | 10.4883 | 4.6672 | 97.8468 | 154.1824 |
| M C5 | 437.6914 | 39.8695 | 38.9553 | 10.2882 | 4.7673 | 225.8664 | 283.1146 |
| A I1 | 333.2077 | 41.592 | 43.837 | 21.8527 | 4.937 | 101.5661 | 175.071 |
| A C1 | 487.5881 | 42.4141 | 41.5527 | 15.9878 | 4.0468 | 262.923 | 328.4188 |
| A C2 | 456.2896 | 43.557 | 44.2868 | 20.2851 | 4.8565 | 201.2263 | 274.7055 |
| A I2 | 316.5454 | 42.0138 | 41.3042 | 17.0887 | 4.1458 | 102.5977 | 168.1307 |
| A I3 | 331.1903 | 42.0412 | 39.8529 | 19.1088 | 4.4406 | 101.5165 | 167.8181 |
| A C3 | 491.3467 | 44.5792 | 41.2898 | 11.286 | 3.786 | 215.4073 | 274.9901 |
| A C4 | 512.4625 | 66.2692 | 44.1744 | 17.1047 | 3.787 | 257.3877 | 325.5683 |
| A I4 | 314.0444 | 40.8849 | 40.5306 | 14.1311 | 6.6001 | 100.6334 | 165.0241 |
| A I5 | 332.5687 | 40.8608 | 40.42 | 20.3388 | 4.5092 | 104.2613 | 172.3039 |
| A C5 | 488.3043 | 43.4423 | 40.5254 | 17.8144 | 8.6545 | 249.5823 | 319.7444 |
| R I1 | 226.4328 | 36.5313 | - | - | - | 87.9522 | - |
| R C1 | 403.6909 | 43.3443 | - | - | - | 226.0048 | - |
| R C2 | 343.5605 | 42.7024 | - | - | - | 173.7873 | - |
| R I2 | 237.9803 | 38.8333 | - | - | - | 95.4461 | - |
| R I3 | 227.8169 | 37.2066 | - | - | - | 84.1162 | - |
| R C3 | 373.6809 | 38.7647 | - | - | - | 212.6359 | - |
| R C4 | 383.4028 | 38.84 | - | - | - | 222.3494 | - |
| R I4 | 265.5397 | 44.5364 | - | - | - | 102.735 | - |
| R I5 | 257.5142 | 40.1316 | - | - | - | 88.7572 | - |
| R C5 | 385.7677 | 41.4053 | - | - | - | 219.2958 | - |

### STOP and ledger (ms)

| Run | Latch | Marker | Proof | Anchor | SQL | Readback | Commit | Ledger | Total |
|---|---|---|---|---|---|---|---|---|---|
| P I1 | 0.0041 | 3.9527 | - | 4.7303 | 4.1204 | 44.0517 | 75.086 | 109.126 | 113.0828 |
| P C1 | 0.0041 | 4.5879 | - | 4.1135 | 4.2591 | 43.0435 | 66.7563 | 183.1157 | 187.7077 |
| P C2 | 0.0043 | 3.0868 | - | 4.7866 | 3.6458 | 39.4368 | 65.6539 | 180.5006 | 183.5917 |
| P I2 | 0.0043 | 4.0792 | - | 3.4811 | 3.595 | 39.5783 | 63.0793 | 96.4097 | 100.4932 |
| P I3 | 0.0043 | 4.837 | - | 3.3944 | 4.5645 | 44.649 | 68.6278 | 101.2406 | 106.0819 |
| P C3 | 0.0039 | 3.2474 | - | 3.908 | 3.8427 | 43.5425 | 70.6773 | 190.4368 | 193.6881 |
| P C4 | 0.005 | 2.6806 | - | 3.5015 | 4.1402 | 38.6106 | 62.9072 | 183.1196 | 185.8052 |
| P I4 | 0.0042 | 3.0079 | - | 3.1565 | 3.7455 | 42.38 | 66.3744 | 98.2007 | 101.2128 |
| P I5 | 0.0042 | 3.6565 | - | 3.5307 | 4.0178 | 41.2016 | 64.7725 | 98.5095 | 102.1702 |
| P C5 | 0.0042 | 2.5491 | - | 3.2797 | 4.1818 | 43.8695 | 70.5482 | 187.2003 | 189.7536 |
| D I1 | 0.0037 | 4.1164 | - | 4.9202 | 4.4657 | 102.264 | 154.7051 | 256.2537 | 260.3738 |
| D C1 | 0.0042 | 3.1054 | - | 233.4668 | 188.2688 | 104.3861 | 573.5363 | 946.3785 | 949.4881 |
| D C2 | 0.0037 | 8.3582 | - | 4.7569 | 4.0988 | 101.561 | 153.8205 | 508.6999 | 517.0618 |
| D I2 | 0.0043 | 4.3782 | - | 3.5152 | 3.746 | 100.7445 | 155.8921 | 255.1451 | 259.5276 |
| D I3 | 0.0038 | 4.3979 | - | 5.2767 | 4.2117 | 99.0823 | 155.8294 | 261.2341 | 265.6358 |
| D C3 | 0.0039 | 10.625 | - | 5.3725 | 3.9632 | 108.1565 | 162.771 | 496.1852 | 506.8141 |
| D C4 | 0.0043 | 3.2291 | - | 6.4238 | 5.7458 | 98.8682 | 156.7552 | 512.9535 | 516.1869 |
| D I4 | 0.0043 | 2.7812 | - | 4.6165 | 3.8214 | 100.8053 | 160.5421 | 257.8489 | 260.6344 |
| D I5 | 0.0035 | 4.6256 | - | 5.0106 | 3.6741 | 102.3338 | 156.9646 | 263.5752 | 268.2043 |
| D C5 | 0.0041 | 5.494 | - | 3.7758 | 3.7848 | 102.9907 | 155.677 | 500.6378 | 506.1359 |
| M I1 | 0.0036 | 4.8032 | - | 5.742 | 4.2283 | 115.387 | 176.728 | 287.0249 | 291.8317 |
| M C1 | 0.0037 | 6.2477 | - | 4.8237 | 3.5815 | 99.2373 | 149.9525 | 496.0973 | 502.3487 |
| M C2 | 0.004 | 326.9738 | - | 4.4582 | 3.5556 | 100.5204 | 150.6605 | 465.2266 | 792.2044 |
| M I2 | 0.0041 | 2.9183 | - | 3.6552 | 4.1206 | 100.0476 | 148.8329 | 238.3624 | 241.2848 |
| M I3 | 0.0041 | 4.6198 | - | 4.4247 | 4.1469 | 102.9263 | 154.203 | 246.4945 | 251.1184 |
| M C3 | 0.004 | 3.7009 | - | 9.959 | 4.1951 | 93.3565 | 149.4101 | 464.7797 | 468.4846 |
| M C4 | 0.0048 | 6.306 | - | 5.4287 | 3.664 | 99.1824 | 150.4415 | 470.7107 | 477.0215 |
| M I4 | 0.0036 | 12.3664 | - | 9.7813 | 8.5021 | 94.6848 | 154.0217 | 241.3741 | 253.7441 |
| M I5 | 0.0043 | 9.1758 | - | 14.8584 | 4.3097 | 100.753 | 163.1029 | 253.9202 | 263.1003 |
| M C5 | 0.004 | 6.9536 | - | 10.3033 | 7.0323 | 95.1583 | 154.5195 | 486.8795 | 493.8371 |
| A I1 | 0.0034 | 9.2454 | - | 13.1754 | 3.7769 | 100.0977 | 161.1935 | 253.0402 | 262.289 |
| A C1 | 0.0039 | 10.295 | - | 19.8225 | 3.8762 | 99.8565 | 168.8728 | 542.6491 | 552.948 |
| A C2 | 0.004 | 12.3522 | - | 18.8194 | 7.1722 | 99.7644 | 169.881 | 522.6644 | 535.0206 |
| A I2 | 0.0036 | 19.3904 | - | 14.6424 | 4.2722 | 109.5779 | 173.7984 | 267.5734 | 286.9674 |
| A I3 | 0.0037 | 14.6186 | - | 18.2381 | 4.9678 | 98.9409 | 164.6275 | 261.9684 | 276.5907 |
| A C3 | 0.0042 | 3.9908 | - | 14.1633 | 3.6238 | 113.0337 | 176.7162 | 522.7786 | 526.7736 |
| A C4 | 0.0042 | 5.9767 | - | 13.1659 | 3.7565 | 97.6317 | 160.2783 | 572.0066 | 577.9875 |
| A I4 | 0.0049 | 12.3114 | - | 14.821 | 4.492 | 113.7559 | 177.045 | 286.5649 | 298.8812 |
| A I5 | 0.0036 | 10.0591 | - | 15.9723 | 3.9715 | 100.5528 | 163.6752 | 253.7828 | 263.8455 |
| A C5 | 0.0038 | 3.1957 | - | 12.0292 | 3.9758 | 99.5586 | 159.7007 | 553.9876 | 557.1871 |
| R I1 | 0.0034 | 19.129 | 39.4256 | 17.2462 | 4.7122 | 96.7193 | 161.9976 | 290.001 | 309.1334 |
| R C1 | 0.0042 | 19.3303 | 38.2822 | 18.8989 | 4.1554 | 94.0309 | 160.0201 | 499.8181 | 519.1526 |
| R C2 | 0.0039 | 3.5576 | 36.6508 | 17.5791 | 3.7688 | 100.4544 | 164.5054 | 462.6067 | 466.1682 |
| R I2 | 0.004 | 16.667 | 41.665 | 11.0407 | 5.8747 | 102.0661 | 165.3338 | 300.7191 | 317.3901 |
| R I3 | 0.0037 | 16.3533 | 36.9953 | 144.1066 | 5.336 | 95.1159 | 288.414 | 413.1567 | 429.5137 |
| R C3 | 0.0036 | 8.2738 | 44.7693 | 13.9433 | 5.0427 | 97.6863 | 159.4816 | 476.9135 | 485.1909 |
| R C4 | 0.0042 | 8.0792 | 36.7555 | 18.256 | 4.7651 | 92.1544 | 156.0554 | 467.4167 | 475.5001 |
| R I4 | 0.0038 | 14.488 | 37.6218 | 15.9137 | 3.8095 | 102.8923 | 166.5817 | 299.5029 | 313.9947 |
| R I5 | 0.0034 | 17.6283 | 38.161 | 16.1312 | 4.9158 | 105.3265 | 169.9905 | 297.2973 | 314.929 |
| R C5 | 0.0038 | 4.6268 | 37.158 | 17.6002 | 3.9376 | 95.8634 | 160.5684 | 477.0335 | 481.6641 |

## Limits and next decision

One synthetic Windows sample set. Other feasible layouts, scheduling tails, physical STOP, watchdog, cancellation and live durability remain unqualified. No SLA or general safe maximum follows. Learning OFF, Restricted, Free-only. No active profile, real product start, VM, elevation, provider, GPU, CI, merge or activation.

Recommend independent review before any wider qualification. Require reconciliation of all 50 totals against 1,000 ms, all ten rejection proofs and the source pins. Keep live use on hold pending separate native latch integration and physical STOP evidence under explicit authorization.
