# FortranPortDX10 (`v0.1.0-alpha`)

**Native TI-990/10A DX10 3.7.0 Port of Alan Beard's TMS9900 FORTRAN Compiler, Native XMA/SDSMAC Code Emitter, TI Appendix B ABI, and Genuine TI Radix-16 Runtime.**

> **Status:** **Alpha (`v0.1.0-alpha`)** — First end-to-end native DX10 compilation, assembly (`XMA`), linking (`XLE`), program mapping (`MPF`), execution (`XTS`), and `LP01` printing (`PF`) verified on TI-990/10A DX10 3.7.0 (`sim990 1.5.0`). Not yet full FORTRAN 77 qualification or production hardware acceptance.

---

## Highlights Verified Natively Inside DX10 3.7.0

Every example below was **compiled natively inside DX10** via `XTS SYS300.DXFTN DXFTN`, **assembled natively** via DX10 `XMA` (`SDSMAC`, 0 errors), **linked natively** via DX10 `XLE` (`SDSLNK 3.6.0`, 0 errors) with separate `PROCEDURE`/`TASK` boundaries, **mapped** via `MPF`, **executed** via `XTS`, and **printed** via `PF` to `LP01`:

| Example | Source | Native DX10 Execution & Verification |
| --- | --- | --- |
| **Greeting** | [`examples/HELLO.F99`](examples/HELLO.F99) | `HELLO FROM DX10 FORTRAN` |
| **Separate `PROCEDURE` Call** | [`examples/CALLER.F99`](examples/CALLER.F99) + [`examples/PLUS.F99`](examples/PLUS.F99) | `CALL RESULT      7     12` (`PLUS` linked as separate `PROCEDURE 2`, TI `BLWP`/`F$RGMY`/`RTWP`, input `7` preserved, `12` returned) |
| **TI Radix-16 & `REAL FUNCTION`** | [`examples/R16DRV.F99`](examples/R16DRV.F99) + [`examples/RADD.F99`](examples/RADD.F99) | `R16 CONST  -0.1000E+01  0.5000E+00 -0.3125E-01  0.1000E+03`<br>`R16 CALC    0.4900E+02  0.5250E+02` (`RADD` as separate `PROCEDURE 2`, bit-exact DNOS F78 1.3.0 constants) |
| **133×133 1D Game of Life (Nakazoto B23/S24)** | [`examples/LIFE133.F99`](examples/LIFE133.F99) | **0.8 s** on TI-990/10A DX10; **133/133 rows exact character-for-character match** against [`tests/expected-life133.txt`](tests/expected-life133.txt); printed via DX10 `PF` to `LP01` |
| **133×133 Mandelbrot Set (TI Radix-16)** | [`examples/MANDEL.F99`](examples/MANDEL.F99) | **8.6 s** on TI-990/10A DX10; full vertically symmetric 133×133 ASCII fractal rendered with genuine TI radix-16 `REAL*4`; printed via DX10 `PF` to `LP01` |

See [`evidence/lp01-pf-evidence-20261230.txt`](evidence/lp01-pf-evidence-20261230.txt) (49,647 bytes across 10 native `PF` reports), [`evidence/pdfs-1403/`](evidence/pdfs-1403/) (10 IBM 1403 wide greenbar PDFs rendered end-to-end via DX10 `PF` -> `/mnt/unsynced` `LP01` -> `lprip` Option A `framed-eoj` -> `sim990_1403_filter` -> `prt1403`), [`evidence/LIFE133-133x133-output.txt`](evidence/LIFE133-133x133-output.txt), and [`evidence/MANDEL-133x133-output.txt`](evidence/MANDEL-133x133-output.txt).

---

## Disposable Working DX10 Disk Image (`media/`)

This repository includes a **working and usable disposable DX10 3.7.0 disk image**:
- [`media/sys300-dx10-fortran-working.dsk.gz`](media/sys300-dx10-fortran-working.dsk.gz) (2.3 MiB compressed, 228 MiB uncompressed; SHA-256 in [`media/SHA256SUMS.txt`](media/SHA256SUMS.txt)).
- Pre-populated with linked `SYS300.DXFTN` (`PROCEDURE FTNCOD` + `TASK DXFTN`), runtime objects (`SYS300.FTNRTO`, `SYS300.FTNFPO`), and all verified sources, emitted XMA assembly, `XMA` listings, `XLE`/`MPF` maps, executables, and outputs.

> **Known Media Caveat — 803 / 815 Cylinder Bug on `SVS`:**  
> This disposable image retains the known **803 / 815 cylinder geometry bug reported by `SVS`**, which is **non-blocking** for compiler development and testing on this working image. The **programmed ETA to solve this geometry issue is after `2027-01-10`**, when the complete port will be replayed onto the clean **`SYS300-pristine` revision**. Treat this image strictly as a **working and usable disposable image** — do not confuse it with the protected `SYS300-pristine` baseline. See [`media/MEDIA-NOTES.md`](media/MEDIA-NOTES.md) and [`handback/SYS300D-PRISTINE-REPLAY-LOG.md`](handback/SYS300D-PRISTINE-REPLAY-LOG.md).

---

## Quick Start (Host Rebuild & Tests)

Requires `gcc` (with `-m32` optional for ILP32 parity), `python3`, and Dave Pitts's `asm990` cross-assembler:

```bash
# 1. Verify TI radix-16 oracle (12/12 DNOS FORT-78 1.3.0 golden witnesses)
python3 tests/test_radix16_oracle.py

# 2. Build host `a99` (with additive -pa XMA mode) and all 9 DX10 SDSMAC objects
python3 scripts/build_dx10.py --out /tmp/dx10-build --asm990 /path/to/asm990
```

To boot the included disposable DX10 disk in `sim990`, build `sim990` with **`-DSIM990_LP01_CANDIDATE -O2`** (required for `LP01` CRU `>180` / IRQ `14` `PF` output) and direct `a p >180 14` to an **unsynced/async mount** (such as `/mnt/unsynced` or `/tmp` tmpfs) so `_IONBF` 1-byte printer writes do not stall on synchronous disk commits. See [`handback/LP01-ASYNC-SYNC-INVESTIGATION.md`](handback/LP01-ASYNC-SYNC-INVESTIGATION.md).

---

## Repository Layout

| Directory / File | Contents |
| --- | --- |
| [`a99/Build/`](a99/Build/) | Width-consistent host `a99` cross-assembler with additive `-pa` native XMA/SDSMAC segment mode |
| [`compiler/`](compiler/) | Native DX10 compiler port (`DX10FORT`, `DX10HOST`, `DX10ENT`, `FORTRAN5_DX10`, `FTN7`, `RADIX16_SCSN`, `FORTRAN1_DX10`, `FORTRAN3_DX10`, `XMA_EMIT`) |
| [`runtime/`](runtime/) | Native DX10 FORTRAN runtime (`FTNRT.A99`: `F$XPRE`, `F$RGMY`, `F$EXCT`, I/O; `FTNFP.A99`: TI radix-16 FP & COMPLEX) |
| [`upstream-sources/`](upstream-sources/) | Unmodified Beard `NCOMPILE/` and `EQUATES/` sources referenced by `build_dx10.py` |
| [`examples/`](examples/) | All 7 verified FORTRAN sources (`HELLO`, `CALLER`, `PLUS`, `R16DRV`, `RADD`, `LIFE133`, `MANDEL`) |
| [`tests/`](tests/) | DNOS radix-16 oracle tests, `a99` bootstrap regression suite, `LIFE133` 133×133 reference |
| [`scripts/`](scripts/) | `build_dx10.py`, end-to-end DX10 `sim990` staging/compile/link/run/`PF` scripts, and `patch_eoj_dsk.py` + `stage7_lprip_eoj_1403.py` (`lprip` `framed-eoj` + `prt1403` PDF replay) |
| [`diffs/`](diffs/) | Git patches and diff summaries from baseline `d05c579` to `25168ea` |
| [`evidence/`](evidence/) | Raw 49,647-byte `LP01` `PF` capture, 10 IBM 1403 greenbar PDFs (`evidence/pdfs-1403/`), 133×133 outputs, compiler listings, `XLE`/`MPF` maps, full JSON bundle |
| [`media/`](media/) | Disposable working `sys300-dx10-fortran-working.dsk.gz`, checksums, and 803/815-cylinder `SVS` media notes |
| [`handback/`](handback/) | `SYS300D-PRISTINE-REPLAY-LOG.md`, session chronicle, prompt addendum, LP01 async/sync report, acceptance report |
| [`ARCHITECTURE-AND-DECISIONS.md`](ARCHITECTURE-AND-DECISIONS.md) | Architectural adaptations, ABI/radix-16 decisions, DX10 memory maps |
| [`BUGS.md`](BUGS.md) | All 11 bring-up bugs caught & fixed, plus known alpha limitations |
| [`CHANGELOG.md`](CHANGELOG.md), [`CREDITS.md`](CREDITS.md), [`REFERENCES.md`](REFERENCES.md) | Version history, full contributor attribution, and primary technical references |
