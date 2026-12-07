# Q2 readiness and targeted Q1 follow-up

Candidate: `97103b5702f2203b635df2f0ce51d20e40705be1`. Q2 execution remains pending individual Project Control approval. All six executable families were located and hashed without invocation. The FreeCAD command-line executable had a valid publisher signature. The other proposed executables were unsigned and the local bytes have yet to be reconciled with independently trusted release artifacts. Package labels and public release listings establish context for that check. Exact executable hashes and paths are retained with the private approval requests.

| Tool | Proposed executable | Fixed Q2 templates | Dependency checks still needed in the guest |
|---|---|---|---|
| ngspice | ngspice_con.exe | rc_charge | Preserve package libraries and startup data. Verify the console build and its DLLs. |
| Gmsh | gmsh.exe | mesh_rectangle, bar_mesh_fem | Verify Windows graphics and runtime imports in batch mode. |
| CalculiX | ccx.exe | axial_bar, bar_mesh_fem | Preserve GNU Fortran, GCC, OpenMP and thread DLLs from the same package. |
| FreeCAD | FreeCADCmd.exe | cad_box | Preserve FreeCAD modules, Qt, OpenCASCADE, Python and their runtime libraries. |
| ParaView | pvpython.exe | volume_integral | Verify packaged VTK, Python and VC runtime. The MPI distribution requires MS-MPI in the guest. Host presence is insufficient. |
| OpenModelica | omc.exe | first_order_decay | Verify the compiler DLL, simulation runtime, bundled compiler and make, including the compiler subprocess chain. |

For a later approved run, stage only the approved package files with a dependency manifest and import them read-only into a fresh offline Sandbox. Copy the selected set into a canonical guest-local tool directory and verify digests again before selecting the executable in a synthetic profile. Use the fixed application template, local scratch, minimal executable search paths and a separate bounded export directory. Record the numerical comparison, exit status, resource measurements and Job and Sandbox cleanup. The mixed Gmsh–CalculiX template requires approval of both exact binaries. Presence and static PE imports do not establish guest loadability or plugin coverage. [ParaView installation requirements](https://docs.paraview.org/en/v6.2.1/UsersGuide/introduction.html)

## Targeted Q1 memory result

The accepted Q1 cases were retained. In a separate qualified offline Sandbox, two single-child Jobs used a 64 MiB limit. A 4 MiB commit succeeded and a 96 MiB request was refused for each allocation method. The native VirtualAlloc call returned error 1455 and Python bytearray raised MemoryError. The Job and Sandbox were independently confirmed stopped.

| Method | PeakJobMemoryUsed before and after the refused request | Private commit before and after | Working set before and after |
|---|---:|---:|---:|
| VirtualAlloc | 14,286,848 → 115,146,752 B | 14,286,848 → 14,286,848 B | 16,719,872 → 16,719,872 B |
| bytearray | 15,273,984 → 116,166,656 B | 15,233,024 → 15,233,024 B | 21,413,888 → 21,413,888 B |

The peak counter can rise across a rejected commit in this fixture. The sampled process counters distinguish that rise from a measurable retained commit or working-set increase. The sample does not establish the kernel's accounting sequence, the continuous physical peak or behavior at the production 4 GiB limit. [Windows Job Object extended limit documentation](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_extended_limit_information)
