# Changelog

All notable changes to **FortranPortDX10** are documented in this file.

## [Unreleased]

### Added
- **Live `lprip` (`lp01-framed-eoj/1`) + `prt1403` IBM 1403 greenbar PDF replay (`evidence/pdfs-1403/`, `scripts/patch_eoj_dsk.py`, `scripts/stage7_lprip_eoj_1403.py`):**
  - Attached `sim990` `LP01` directly to `/mnt/unsynced` and ran `lprip serve --native-mode framed-eoj` live against Option A (`OQ$COPY` + `D300C` guest hook, verified 100% bit-exact against `lp01-native-eoj/fixtures.json`).
  - Automatically framed and sealed all 10 `PF` jobs (`0` unresolved wire bytes, `[POST-EOJ-PF SVS OK]: True`) and rendered wide 133-column IBM 1403 greenbar PDFs for `LIFE133` and `MANDEL` compiler listings, `XMA` assembly listings, `XLE` link maps, `MPF` memory maps, and 133×133 outputs.

## [v0.1.0-alpha] — 2026-12-30

### Added
- **Additive `-pa` native XMA/SDSMAC output mode in `a99`** (`a99/Build/`): emits TI-990 `PSEG`/`DSEG`/`CSEG`/`DEF`/`REF` assembly while keeping all 7 original TI-99/Geneve `.x99` outputs 100% byte-identical (`167/167` bootstrap checks across `gcc-O0`, `gcc-O2`, `clang-O2`, `gcc-sanitized` ASan/UBSan, plus verified ILP32 `gcc -m32` vs LP64 byte parity against unmodified parent `30471436`).
- **Native DX10 3.7.0 compiler hosting (`compiler/`):**
  - `DX10HOST.A99`: replaces Geneve/MDOS `FORTRAN6.A99` with native DX10 `XOP @DXIOB,15` file I/O and `>16` EOP SVCs; maps LUNOs `>21..>27` (`>20` optional command line, default `/OL22 /LL23 L21`); allocates `DXWSP`, `HWS`, `DXIOB`, `DXBUF`, `SA1` (`>1800`), and `SA2` (`>2800`) strictly in task-private `DSEG`.
  - `DX10ENT.A99`: 10-byte `TASK DXFTN` entry vector separating task entry from shared read-only `PROCEDURE FTNCOD`.
  - `FORTRAN5_DX10.A99`: replaces fixed `AORG >8A00` with relocatable `CSEG 'FORT5'`.
  - `FORTRAN1_DX10.A99`: removes Geneve memory XOPs and all 6 privileged `LIMI` instructions; integrates `RADIX16_SCSN.A99`; moves mutable locals to `DSEG`.
  - `FORTRAN3_DX10.A99` + `XMA_EMIT.A99`: emits native XMA (`SDSMAC`) assembly, DX10 `MAIN` prologue (`DATA WSP,PSTART,0 / BLWP @F$XPRE`), TI `0946260-9701` Appendix B subprogram prologue (`BL @F$RGMY / DATA N / DATA D0+4 / PNAME`), TI `BLWP` call with `+1` indirect tag and caller `R0..R3` function return via `*R13`, and constant-argument `Cxxxx` literal pool.
  - `RADIX16_SCSN.A99`: 64-bit decimal-to-TI-radix-16 parser verified 12/12 bit-exact against DNOS FORT-78 1.3.0 golden witnesses.
- **Native DX10 runtime (`runtime/`):**
  - `FTNRT.A99`: `F$XPRE`, `F$RGMY`, `F$EXCT` formatted I/O (`136`-byte `LINEBF` supporting 133-column printer records, `133A1`, `Iw`, `Zw`, `Aw`, `Ew.d`/`Dw.d`/`Fw.d`, `'...'`/`>0D` literals, `nX`, `nH`, `/`), `STOP$`, `NSTOP$`, `PAUSE$`, `CGTEX$`, `J4MUL$`, `J4DIV$`.
  - `FTNFP.A99`: genuine TI radix-16 `REAL*4`, `COMPLEX*8`, integer/float conversions, comparisons, and decimal round-to-nearest formatter `R16FMT`.
- **Verified native DX10 examples (`examples/`):**
  - `HELLO.F99`, `CALLER.F99` + `PLUS.F99`, `R16DRV.F99` + `RADD.F99`, `LIFE133.F99` (133×133 Nakazoto B23/S24 1D Game of Life, seed 73), `MANDEL.F99` (133×133 Mandelbrot Set in TI radix-16 `REAL*4`).
- **Build, test, replay, evidence, and disposable media (`scripts/`, `tests/`, `diffs/`, `evidence/`, `media/`, `handback/`):**
  - Reproducible `scripts/build_dx10.py` + `tests/test_radix16_oracle.py`.
  - Raw 49,647-byte DX10 `PF` (`LP01`) capture (`evidence/lp01-pf-evidence-20261230.txt`), 133×133 outputs, compiler listings, `XLE`/`MPF` maps, and full JSON evidence bundle.
  - Disposable working DX10 disk image `media/sys300-dx10-fortran-working.dsk.gz` (retaining known 803/815-cylinder `SVS` bug, programmed ETA to solve after `2027-01-10` on `SYS300-pristine`).

### Fixed
- Upstream Beard TMS9900 division sign bug in `FORTRAN3_DX10` (`SUB51`/`SUB54`: `ANDI R2,>8000` -> `ANDI R1,>8000`).
- `FORTRAN3_DX10` (`OPC6F`): replaced two's-complement `NEG R5` with TI radix-16 sign-magnitude unary negate `SUB21F` (`MOV R5,R5 / JEQ $+6 / AI R5,>8000`) for `REAL*4`/`REAL*8`.
- `FORTRAN3_DX10` (`GENAD2`): fixed `PGSPRT` exclusive lower-bound off-by-one (`JL` -> `JLE`) and preserved `R3` across `M39CVR`.
- `FORTRAN3_DX10` (`XMACLR`/`XMACP6`): eliminated `XMASV2` save-slot aliasing that zeroed subprogram argument counts; added `LI R3,D0` restore after 4-word function returns.
- `DX10HOST` & `FTNRT`: fixed `CLRIOB`/`CLRRTB` `R1` clobber (`R1` -> `R12`), moved `DXEOP`/`RTEOP` to writable `DSEG`, corrected `DEFCMD` option syntax (`/OL22 /LL23 L21`), fixed `CTOPEN` reuse/close, replaced `SRC` with zero-filling `SLA` in `DOSTRT`/`KXLA`, widened `LINEBF` to 136 bytes.
- `FTNFP`: fixed `UNPK4` `R11` save, `M32X10` zero-carry guard, `EDIV4` divisor MSB overflow (`A >> 5`, `B >> 1`, preshift `REM`), and `R16FMT` leading-zero normalization + decimal round-to-nearest.
