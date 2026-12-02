# NEXUS Release Qualification

## Product boundary

RTPS2 is a PS2-side NEXUS frontend and host-side package/recipe tooling. Recipe validation is descriptive and non-executing: it must not extract untrusted archives, invoke shell commands, mount storage, reset the IOP, or write a console filesystem.

## Automated acceptance

A candidate must pass both workflows where applicable:

- host Python regression suite and shell launcher checks;
- native EE compile/link and ELF architecture validation;
- recipe field allowlist, path normalization, source/destination collision and dependency-budget tests;
- staging-root and archive inspection safety tests;
- deterministic catalog, navigation and FileXio adapter host tests.

Run the host suite from the repository root using the documented project test command. Native cross-compilation is a build check, not an emulator or device boot.

## PCSX2 qualification

Before a release candidate is considered for emulator use, record:

1. PCSX2 version and host platform.
2. ELF SHA-256 and exact build workflow run.
3. PAL/NTSC mode, resolution and framebuffer screenshots.
4. Controller mapping and navigation behavior.
5. Empty, populated and malformed catalog cases.
6. Read-only storage scan behavior, including unavailable roots.

A successful native build alone is not a PCSX2 pass.

## Physical PS2 qualification

A physical-console pass must identify the SCPH model, BIOS, memory-card/HDD/MMCE/USB setup and OPL/Neutrino/POPS versions. Confirm boot, controller input, read-only scan, storage availability and safe exit. Any future write/installer path needs a separate backup, rollback and explicit-confirmation test plan.

## Release blockers

- Recipe execution or device writes enabled without an independently reviewed transaction/rollback design.
- Any unsafe, ambiguous, case-colliding or over-budget path accepted.
- Staging cleanup allowed to follow a symlink root.
- A release claim based only on host tests or cross-compilation.
- Unverified OPL/Neutrino/POPS command assumptions.

## Target

The next release target remains **unassigned**. Preserve existing tags and artifacts. Do not publish a PS2 ELF until the project owner approves the version and the emulator/device evidence is recorded.
