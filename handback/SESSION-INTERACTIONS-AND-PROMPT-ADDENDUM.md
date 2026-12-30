# Session Interactions, Decisions, & Replay Prompt Addendum (2026-12-30)

**Project owner:** Frederico Carlos Wilhelms  
**Local host:** Debian Linux `x86_64` (`6.1.0-22-amd64`), `gcc 14.2.0-19` (`-m32` multilib), `clang 19.1.7`, `asm990 2.4.9`, `sim990 1.5.0` (`-DSIM990_LP01_CANDIDATE -O2`), `sim990 3.6.1`, Antigravity agent.

---

## 1. Chronological Session Interactions & Owner Decisions

1. **Handover ingestion & owner policy overrides:**
   - Verified and unpacked `FRTRNADAPT-FULL-WORKSPACE-20261230.zip` (`handover_tools.py verify` PASS, 550 relative symlinks updated).
   - Owner confirmed:
     - 815-cylinder geometry is optional and non-blocking for this run.
     - Working `.dsk` image is a valid, usable disposable image; modifications on it are permitted (protected original archives remain untouched).
     - All implementations, experiments, modifications, notes, and observations must be recorded for future replay on `sys300D-pristine`.
2. **Host toolchain installation:**
   - Host lacked `gcc-multilib` (`gcc -m32`) and `clang`; user installed both.
   - Verified `port/dx10/check_bootstrap.py` **167/167 PASS** (`gcc-O0`, `gcc-O2`, `clang-O2`, `gcc-sanitized` ASan/UBSan) and **100% byte-for-byte ILP32 vs LP64 parity** against unmodified parent `30471436`.
3. **DNOS FORT-78 1.3.0 ABI & Radix-16 Oracle:**
   - Booted local `sim990-361` on disposable DNOS 1.3.0 media, compiled `ABI1`–`ABI3` and `NUM2`, and confirmed exact TI Appendix B `BLWP`/`F$RGMY`/`RTWP` calling convention, caller `R0..R3` numeric function returns via `*R13`, named `COMMON` in `CSEG`, absence of `CHARACTER*(*)`/`SAVE` in DNOS F78 1.3.0, and 12 bit-exact TI radix-16 golden witnesses.
4. **Native DX10 Compiler Port & Initial Acceptance Gate:**
   - Added additive `-pa` native XMA/SDSMAC output mode to `a99` (commit `049a973`; zero change to `.x99` outputs).
   - Ported Beard's FORTRAN compiler and built native DX10 runtime (`DX10HOST`, `DX10ENT`, `FORTRAN5_DX10`, `FTN7`, `RADIX16_SCSN`, `FORTRAN1_DX10`, `FORTRAN3_DX10`, `XMA_EMIT`, `FTNRT`, `FTNFP`; commit `518c6d5`).
   - Linked `SYS300.DXFTN` natively via DX10 `XLE` (`0 ERRORS, 0 WARNINGS`), and compiled/assembled/linked/ran `HELLO`, `CALLER`+`PLUS` (separate `PROCEDURE PLUS`), and `R16DRV`+`RADD` (separate `PROCEDURE RADD`) entirely inside DX10 3.7.0.
5. **133×133 Smoke Tests (`LIFE133` & `MANDEL`), `PF` to `LP01`, and LP01 Sync Investigation:**
   - Owner requested:
     - 1D Game of Life (Nakazoto B23/S24, 133 cols × 133 rows) in FORTRAN.
     - Mandelbrot Set (adapted from All Things Open F77 tutorial, 133 cols × 133 rows) in FORTRAN.
     - `PF` (Print File) both results alongside compiler listings and memory maps as evidence.
     - Investigate `CpuBoard/TMS99000` LP01 async/sync behavior (user created `/mnt/unsynced` for LP01 speed).
     - Include disposable working `.dsk.gz` with explicit **803/815-cylinder `SVS` bug** note (programmed ETA to solve after `2027-01-10` with `SYS300-pristine` revision) and note that it is a working, usable disposable image.
     - Package as standalone Git project `FortranPortDX10`, publish to GitHub (`fredcwbr/FortranPortDX10`), tag as alpha (`v0.1.0-alpha`), and record these amendments in the handback.
   - Running `MANDEL` exposed two real floating-point bugs (`EDIV4` divisor MSB overflow on `3.0/132.0`, and Beard two's-complement `NEG R5` emitted for `REAL*4`/`REAL*8` unary minus instead of TI radix-16 sign-magnitude `AI R5,>8000`); both were fixed, verified, and committed (`25168ea`).
   - Widened `FTNRT` `LINEBF` from 132 to 136 bytes (`133A1`), verified `LIFE133` **133/133 rows exact character-for-character match** against `ti990-life/expected-500x133.txt[:133]` (0.8s), verified symmetric 133×133 `MANDEL` (8.6s), and captured **49,647 bytes** of native DX10 `PF` output on `LP01` across all 10 reports.

---

## 2. Prompt Addendum for Replaying or Continuing on Another Computer

Copy and paste the block below as context when resuming on another machine or replaying onto `sys300D-pristine`:

> **DX10 FORTRAN Port (`FortranPortDX10` v0.1.0-alpha) — Continuation & Replay Addendum:**
> - **Repository:** `https://github.com/fredcwbr/FortranPortDX10` (tag: `v0.1.0-alpha`, alpha code).
> - **Working `fortran99` branch:** `b_cosci_dx10_fortran` at commit `25168ea` (parent commits `518c6d5`, `049a973`, `d05c579`).
> - **Disposable disk image (`media/sys300-dx10-fortran-working.dsk.gz`):** Usable working DX10 3.7.0 image containing linked `SYS300.DXFTN`, runtime objects (`SYS300.FTNRTO`, `SYS300.FTNFPO`), and all verified fixtures (`HELLO`, `CALLER`+`PLUS`, `R16DRV`+`RADD`, `LIFE133`, `MANDEL`). **Known media caveat:** retains the 803/815-cylinder `SVS` geometry bug (programmed ETA to resolve after `2027-01-10` with the `SYS300-pristine` revision).
> - **LP01 / `PF` host rule:** Always compile `sim990` with `-DSIM990_LP01_CANDIDATE -O2` so `simlp01_candidate.h` handles LP01 parallel CRU `>180` / IRQ `14` handshaking and unbuffered visibility, and point `a p >180 14 <path>` to an **unsynced/async mount** (such as `/mnt/unsynced` or `/tmp` tmpfs) so per-byte `_IONBF` writes do not stall on synchronous disk commits.
> - **Replay onto `sys300D-pristine`:** Follow `handback/SYS300D-PRISTINE-REPLAY-LOG.md` Section 6 (host `build_dx10.py` -> SIMH `.tap` `XB` import ending with `EBATCH` -> `XLE SYS300.DXFTNK` -> native `XTS DXFTN` / `XMA` / `XLE` / `MPF` / `XTS` / `PF`).
> - **Next engineering increments (post-v0.1.0-alpha):**
>   1. Full 56-bit `REAL*8` mantissa arithmetic in `FTNFP.A99` (`DADD$`/`DSUB$`/`DMUL$`/`DDIV$`; currently `RADIX16_SCSN.A99` emits exact 56-bit constants while `D*` ops delegate to 32-bit helpers).
>   2. True fixed-point `Fw.d` layout in `R16FMT`, formatted `READ` input scanning, unformatted/direct-access I/O, array I/O (`ARRYIO`), and intrinsic math library (`SIN`, `COS`, `SQRT`, `EXP`, `ALOG`, `ATAN`).
>   3. Clean replay and acceptance run on the post-`2027-01-10` `SYS300-pristine` 815-cylinder revision.
