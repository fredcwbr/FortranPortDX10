# FrtrnAdapt — Replay Log for `sys300D-pristine`

**Project owner:** Frederico Carlos Wilhelms  
**Local root:** `/home/fredcw/co-scientist/FrtrnAdapt`  
**Started:** 2026-12-30  
**Purpose:** Record all local host inspections, toolchain setup, implementations, experiments, modifications, and observations so every validated change can be replayed cleanly on `sys300D-pristine`.

---

## 1. Local Host & Handover Ingestion (2026-12-30)

### 1.1 Host Environment
- **OS / Kernel:** Debian Linux (`6.1.0-22-amd64 x86_64`), architecture `amd64`
- **Available tools at inspection:**
  - `gcc`: Debian `14.2.0-19` (`/usr/bin/gcc`)
  - `g++`: `/usr/bin/g++`
  - `python3`: `/usr/bin/python3`
  - `make`, `git`, `cmake`, `as`, `ld`, `unzip`, `sha256sum`: present
  - Sanitizers (`libasan8` 14.2.0-19, `libubsan1` 14.2.0-19): **PASS** (`gcc -fsanitize=address,undefined` compiles and links cleanly)
- **Missing tools at inspection:**
  - `gcc -m32` (32-bit ILP32 target): **FAIL** — missing 32-bit CRT/libc/libgcc (`gcc-multilib` / `libc6-dev-i386`, candidate `4:14.2.0-1` / `2.41-12+deb13u6`)
  - `clang`: **MISSING** (candidate `1:19.0-63` in Debian trixie)

### 1.2 Handover Archive Verification & Extraction
- Source archive: `/home/fredcw/co-scientist/Download_tmp/FRTRNADAPT-FULL-WORKSPACE-20261230.zip`
- SHA-256 check (`sha256sum -c HANDOVER-ZIP-SHA256.txt`): **PASS**
- Extracted into `/home/fredcw/co-scientist` (populating `/home/fredcw/co-scientist/FrtrnAdapt/`).
- Pre-relocation `handover_tools.py verify`: **PASS** (`file: 4515`, `symlink: 550`, `directory: 1296`, `failures: []`, `unmapped_absolute_links: []`).
- Symlink relocation (`handover_tools.py links --apply`): **550 symlinks** converted from `/home/sprite/workspace/...` to relative paths inside `/home/fredcw/co-scientist/FrtrnAdapt`.
- Post-relocation `handover_tools.py verify`: **PASS** (`failures: []`).

### 1.3 Baseline Repository States (Verified Unmodified)
- **Compiler repo:** `/home/fredcw/co-scientist/FrtrnAdapt/co-scientist-outputs/Fortran compiler for TMS9900 and TI990/fortran99`
  - Branch: `b_cosci_dx10_fortran`
  - HEAD: `d05c57956e46ef559d5ba9accdc910f728139bf3`
  - Working tree: clean
- **CpuBoard/simulator repo:** `/home/fredcw/co-scientist/FrtrnAdapt/co-scientist-outputs/Discuss - Build a full-sector DX10 installation-media experiment/CpuBoard`
  - Branch: `b_cosci_dual_tiline`
  - HEAD: `d7af9b7665ff3fc25f06ec394cd386c01e15f40b`
  - Working tree: clean

### 1.4 Initial Local Verification Runs (Pre-Package Install)
1. **Console helper unit tests:**
   - Command: `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s TMS99000/tests -p test_fortran_reference_console.py -v`
   - Result: **17/17 PASS**
2. **Bootstrap check (`port/dx10/check_bootstrap.py`):**
   - Command: `PYTHONDONTWRITEBYTECODE=1 python3 port/dx10/check_bootstrap.py --out /tmp/frtrnadapt-bootstrap-local-pre`
   - Result: **125/126 checks PASS** (`gcc-O0`, `gcc-O2`, `gcc-sanitized` all passed with identical object hashes); **1 failure**: `clang-O2/tool-available` (`clang` not yet installed).

### 1.5 Owner Policy Notes for This Run
- 815-cylinder geometry is optional and non-blocking for this run.
- Working `.dsk` image is treated as a disposable valid image; modifications on the working `.dsk` are permitted (original protected archives remain untouched).
- All implementations, experiments, modifications, notes, and observations will be appended here for clean replay on `sys300D-pristine`.

---

## 2. Host Toolchain Completion, ILP32 Parity, & Local Tool Rebuild (2026-12-30)

### 2.1 Toolchain Installed
- User installed `gcc-multilib` and `clang` (`Debian clang 19.1.7`).
- Re-ran `port/dx10/check_bootstrap.py --out /tmp/frtrnadapt-bootstrap-local`: **167/167 checks PASS** (`gcc-O0`, `gcc-O2`, `clang-O2`, `gcc-sanitized`).
- Genuine **ILP32 (`gcc -m32`) vs LP64 comparison** (`/tmp/frtrnadapt-ilp32-compare/summary.json`):
  - Built unmodified parent `304714361844cf35c9d28038d27f15bd0337b388` under `gcc -m32 -O0`, fixed `d05c579` under `gcc -m32 -O2`, and fixed `d05c579` under LP64 `gcc -O2`.
  - All 7 compiler modules (`fortran1`, `fortran2`, `fortran3`, `fortran4`, `fortran6`, `fortran7`, `ii$s`) matched **100% byte-for-byte** across all three builds (0 errors).

### 2.2 Local Host Tools Rebuilt (`/tmp/frtrnadapt-tools/bin/`)
- `sim990-150`: built from `CpuBoard/TMS99000/software/ti990_os/sim990` (maintained DX10 `/10A` simulator).
- `sim990-361`: built from `.handover/session-tmp/dnos-fortran-20261230/upstream/sim990` (upstream DNOS `/12` simulator, with `ti990-12.rom`).
- `asm990`: TI-990 SDSMAC cross-assembler 2.4.9 built from `.handover/session-tmp/dnos-fortran-20261230/upstream/asm990`.

---

## 3. DNOS FORT-78 1.3.0 ABI & Radix-16 Oracle Measurements

Booted local `sim990-361` on disposable copies of `dnos_130.dsk` + `user.dsk`, compiled `USERS.ABI1`, `USERS.ABI2`, `USERS.ABI3`, and `USERS.NUM2` natively under DNOS FORT-78 1.3.0, and extracted raw SDSMAC objects and listings via `readseq.py`:

- **Calling Convention (`0946260-9701` Appendix B + DNOS `ABI1O`):**
  - Caller: `BLWP @SUB / DATA N / DATA arg1 ... argN` (even address = direct, low bit `1` = indirect pointer).
  - Callee: `<SUB> DATA WSP, PSTART / PSTART BL @F$RGMY / DATA N / DATA D0+4 / PNAME TEXT '<NAME6>'`, `WSP` + 3-word traceback (`DATA PNAME, PSTART, 1`) in `DSEG`, returns via `RTWP`.
  - Numeric `FUNCTION` return ABI (measured directly in DNOS `IADD`, `RADD`, `DADD`, `CADD` objects): ALL numeric functions return in caller's workspace registers starting at `*R13`: `R0` (`INTEGER*2`), `R0..R1` (`REAL*4` / `INTEGER*4`), `R0..R3` (`DOUBLE PRECISION` / `COMPLEX*8`).
  - Named `COMMON /BLK/` allocates in named `CSEG`.
  - DNOS FORT-78 1.3.0 itself rejected `CHARACTER*(*)`, `CHARACTER*n FUNCTION`, `SAVE`, and substrings `S(1:2)` as syntax errors — not invented here.
- **TI Radix-16 Golden Bit Witnesses (measured directly in DNOS `USERS.NUM2O`):**
  - `0.0` = `0000 0000`, `1.0` = `4110 0000`, `-1.0` = `C110 0000`, `0.5` = `4080 0000`, `-0.03125` = `BF80 0000`, `100.0` = `4264 0000`, `0.1` = `4019 999A`, `3.5` = `4138 0000`, `-2.0` = `C120 0000`, `1.0E-10` = `386D F37F`, `0.1D0` = `4019 9999 9999 999A`, `CMPLX(1.0,-2.0)` = `4110 0000 C120 0000`.

---

## 4. Implementation Summary (Git Commits on `fortran99` `b_cosci_dx10_fortran`)

### 4.1 Commit `049a973` — Additive `-pa` Native XMA/SDSMAC Output Mode in `a99`
- Modified: `a99/Build/{a99.h, a99proto.h, a99main.c, a99pass1.c, a99pass2.c, a99psop.c}`.
- Adds `-pa` option to emit native TI-990 XMA/SDSMAC assembly (`PSEG`/`DSEG`/`CSEG`/`DEF`/`REF`) for cross-assembly by `asm990` and linking by DX10 `XLE`.
- All 7 original `.x99` outputs remain **100% byte-identical** (`check_bootstrap.py` 167/167 PASS).

### 4.2 Commit `518c6d5` — Native DX10 Compiler Port & TI-ABI/Radix-16 Runtime
- **Compiler (`port/dx10/compiler/`):**
  - `DX10FORT.EQ9`: `GENEVE=1`, `DX10=1`, `TMS9995=0`.
  - `FORTRAN5_DX10.A99`: replaces fixed `AORG >8A00` with `CSEG 'FORT5'` / `CEND`.
  - `DX10HOST.A99`: native DX10 `XOP @DXIOB,15` file I/O (`>00` OPEN, `>01` CLOSE, `>02` CLOSE+EOF, `>09` READ ASCII, `>0B` WRITE ASCII, `>0E` REWIND) and `>16` EOP (in RW `DSEG`), word-aligned `DXBUF`, LUNO mapping `>21..>27` (`>20` optional cmdline, default `/OL22 /LL23 L21`), `DXWSP`, `HWS`, `SA1BUF..SA1END` (`>1800`), `SA2BUF..SA2END` (`>2800`) strictly in task-private `DSEG`.
  - `DX10ENT.A99`: 10-byte `TASK DXFTN` entry vector (`DATA DXWSP, DXSTRT, 0 / DXSTRT B @DXMAIN`) separating `TASK` from `PROCEDURE FTNCOD`.
  - `FTN7.A99`: DX10 compiler version banner (`VERSNO`, `FORT7E`).
  - `RADIX16_SCSN.A99`: 64-bit decimal-to-TI-radix-16 parser (80-bit `DIV 10`, nearest rounding), verified 12/12 bit-exact against DNOS witnesses (`port/dx10/test_radix16_oracle.py`).
  - `FORTRAN1_DX10.A99`: Pass 1 adapted to DX10 (`LWPI DXWSP`, all Geneve memory XOPs and all 6 privileged `LIMI` instructions removed, all mutable locals moved to `DSEG`, `GENFLC` uses `ORI R0,>8000` sign-magnitude, integrated `RADIX16_SCSN.A99`).
  - `XMA_EMIT.A99` + `FORTRAN3_DX10.A99`: Pass 2 adapted to DX10 (`TMS9995=0`, fixed upstream TMS9900 division sign bug `ANDI R2,>8000` -> `ANDI R1,>8000` in `SUB51`/`SUB54`, all mutable cells moved to `DSEG`, native XMA emitter emitting `IDT`/`DEF`/`REF`/`DSEG`/`CSEG 'BLANK'`/`PSEG`/`END`, DX10 `MAIN` prologue, TI Appendix B subprogram prologue/call/return, constant-argument `Cxxxx` literal pool, `R3=D0` restore after 4-word function calls).
- **Runtime (`port/dx10/runtime/`):**
  - `FTNRT.A99`: `F$RGMY`, `F$XPRE`, `F$EXCT` formatted I/O (`STARTI`/`SCLRIO`/`ARRYIO`/`CHARIO`/`STOPIO`, Beard `>0D` `EFAKEQ` and `'` strings, `nX`, `nH`, `/`, `Iw`, `Zw`, `Aw`, `Fw.d`/`Ew.d`/`Dw.d`), `STOP$`, `NSTOP$`, `PAUSE$`, `CGTEX$`, `J4MUL$`, `J4DIV$`, `ADDCH$`, `SUBCH$`, `NUMBC$`.
  - `FTNFP.A99`: TI radix-16 `AADD$`, `ASUB$`, `AMUL$`, `ADIV$`, `ACMP$`, `DADD$`..`DCMP$`, `CADD$`..`CNEG$`, integer<->radix-16 conversions (`IACVT$`..`DJCVT$`), and decimal round-to-nearest `R16FMT`.
- **Build & Test Scripts (`port/dx10/`):**
  - `build_dx10.py`: single-command host build of `a99` and all 9 SDSMAC `.obj` modules + sequential SDSMAC tag verification (0 errors, 0 duplicate DEFs, 0 unresolved REFs).
  - `test_radix16_oracle.py`: 12/12 DNOS witness unit test.

---

## 5. Key Bugs Caught & Fixed During Native DX10 Bring-Up

1. **DX10 SCI command/batch discipline:** Batch command on DX10 3.7.0 is `XB` (not `BS`); terminate batch tapes with `EBATCH`; after `XMA`/`XLE`/`XB`, wait via `WAIT` until `== FOREGROUND COMMAND EXECUTING ==` clears; release reassigned LUNOs with `RL` before calling `AL` again.
2. **Beard `MOVNAM` option syntax:** Requires no space after option switch (`/OL22 /LL23 L21`, not `/O L22 /L L23 L21`).
3. **`DX10HOST` `CTOPEN` lifecycle:** Lazily opened LUNO `>26` must be reused by `COPFI$(6)` (avoiding double-open error) and closed with `CLOSE+EOF` (`>0226`) in `CMENU$`.
4. **`CLRIOB` / `CLRRTB` `R1` clobber (caught via `sim990` CPU trace `t 0`):** Both helpers used `R1` as their clear-loop counter, clobbering `R1` (caller buffer pointer in `ECMDST`) to `0` and causing a memory-protection trap at `>FFFF`. Fixed by using `R12` and moving `DXEOP`/`RTEOP` from read-only `PSEG` to writable `DSEG`.
5. **`XMACLR` / `XMACP6` save-slot aliasing on `XMASV2`:** Caused `XMASPR` to emit `DATA >0000` instead of `DATA >0002` for `PLUS(A,B)`. Fixed by giving `XMACLR` and `XMACP6` dedicated save words (`XMASVC..XMASVF`).
6. **`FTNRT` `DOSTRT` / `KXLA` bit-shift wrap-around:** `SRC R4,14` / `SRC R4,15` rotated the `WRITE` bit (`>8000`) into parameter 7 (`ORD`), consuming an extra instruction word from the caller stream. Fixed by replacing with zero-filling `SLA R4,2` and `SLA R4,1`.
7. **`FORTRAN3_DX10` `GENAD2` `PGSPRT` boundary off-by-one:** `PGSPRT` is the exclusive lower bound of `RGSPRO` (and the last word of `RCONST`), so `JL GENA2P` misclassified the final constant (`52.6` in `R16DRV`) as an external subprogram (`H96000`) and let `M39CVR` clobber `R3`. Fixed to `JLE GENA2P` plus saving/restoring `R3` around `M39CVR`.
8. **`FTNFP` `UNPK4` `R11` clobber & `M32X10` zero-carry guard & `R16FMT` rounding:** `UNPK4` called `BL @UNP1` without saving `R11` (infinite loop on first `AMUL$`); `M32X10` shifted right even when `R2==0`; `R16FMT` truncated decimal digits. All three fixed, yielding exact rounded output (`-0.1000E+01`, `0.5000E+00`, `-0.3125E-01`, `0.1000E+03`, `0.4900E+02`, `0.5250E+02`).

---

## 6. Exact Replay Recipe for `sys300D-pristine`

### Step A — Build the 9 SDSMAC Objects on Host
```bash
python3 "port/dx10/build_dx10.py" --out /tmp/dx10-objs --asm990 /path/to/asm990
```
Produces (all 0 errors, 0 duplicate DEFs, 0 unresolved REFs):
`fortran1.obj`, `fortran2.obj`, `fortran3.obj`, `fortran4.obj`, `ftn7.obj`, `dx10host.obj`, `dx10ent.obj`, `ftnrt.obj`, `ftnfp.obj`.

### Step B — Import Objects & Link Control File into DX10 via `MT01` (`XB`)
Pack 80-byte SIMH `.tap` records (`<I 80` + 80-byte ASCII record + `<I 80`, ending with two `<I 0` EOF marks):
- `.DATA SYS300.<NAME>,REPLACE=YES` ... `.EOD` for each of the 9 `.obj` files:
  `FORT1O`, `FORT2O`, `FORT3O`, `FORT4O`, `FTN7O`, `DXHOSTO`, `DXENTO`, `FTNRTO`, `FTNFPO`.
- `.DATA SYS300.DXFTNK,REPLACE=YES` ... `.EOD`:
  ```text
  FORMAT IMAGE,REPLACE
  PROCEDURE FTNCOD
  INCLUDE SYS300.FORT1O
  INCLUDE SYS300.FORT2O
  INCLUDE SYS300.FORT3O
  INCLUDE SYS300.FORT4O
  INCLUDE SYS300.FTN7O
  INCLUDE SYS300.DXHOSTO
  TASK DXFTN
  INCLUDE SYS300.DXENTO
  END
  ```
- End batch tape with `EBATCH`.
- Inside DX10 SCI (after `IDT`):
  1. `XB` -> `INPUT ACCESS NAME: MT01`, `LISTING ACCESS NAME: SYS300.IMPOUT` -> `WAIT` (expect `BACKGROUND EXECUTION HAS COMPLETED:`).
  2. `XLE` -> `CONTROL: SYS300.DXFTNK`, `OUTPUT: SYS300.DXFTN`, `LIST: SYS300.DXFTNM`, `80`, `59` -> `WAIT` (expect `LINK EDITOR COMPLETED, 0 ERRORS, 0 WARNINGS:`).
  3. `MPF` -> `SYS300.DXFTN`, `SYS300.DXFTNP` (expect `PROCEDURE 01 FTNCOD 7EFE 0000`, `TASK 01 DXFTN 48FA 7F00 P1=01/Y`).

### Step C — Compile, Assemble, Link, and Execute FORTRAN Units Natively in DX10
For each FORTRAN unit (`SRC` -> `ASM`, `LST`, `CRT`):
1. Create empty output files (`.DATA <file>,REPLACE=YES` / `.EOD`) for `ASM`, `LST`, `CRT`, `SYS300.FTNSC1`, `SYS300.FTNSC2`.
2. Assign LUNOs (`AL`): `>21`=`SRC`, `>22`=`ASM`, `>23`=`LST`, `>24`=`SYS300.FTNSC1`, `>25`=`SYS300.FTNSC2`, `>26`=`CRT` (`PROGRAM FILE?: NO`).
3. Compile natively: `XTS` -> `SYS300.DXFTN`, `DXFTN`, `0`, `0`, `ME`.
4. Release LUNOs `>21..>26` (`RL`) before compiling the next unit.
5. Assemble natively: `XMA` -> `ASM`, `OBJ`, `XMALST`, `ST01`, `""`, `""`, `80`, `60` -> `WAIT` (expect `0000 ERRORS, 0000 WARNINGS`).
6. Link natively via `XLE` (`PROCEDURE FTNRT` with `SYS300.FTNRTO` + `SYS300.FTNFPO`, optional separate `PROCEDURE <SUB>` with `SYS300.<SUB>O`, `TASK <MAIN>` with `SYS300.<MAIN>O`) -> `WAIT` (`0 ERRORS, 0 WARNINGS`), verify with `MPF`.
7. Execute natively: `.DATA <OUT>,REPLACE=YES` / `.EOD`, `AL >20 <OUT> NO`, `XTS <IMG> <TASK> 0 0 ME`, `RL >20`.

---

## 7. Verified Native DX10 Acceptance Gate Results (2026-12-30)

All evidence exported in `DX10-FORTRAN-NATIVE-GATE-EVIDENCE-20261230.json` (133,466 bytes):
- **Compiler link (`SYS300.DXFTN`):** `0 ERRORS, 0 WARNINGS` (`FTNCOD` `0000..7EFD`, `DXFTN` `7F00..C7F9`, `FORT5` `C20E..C7F9`).
- **Native compilation (`XTS DXFTN`) & assembly (`XMA`):** `0 ERRORS, 0 WARNINGS` on all 5 units (`HELLO`, `CALLER`, `PLUS`, `R16DRV`, `RADD`).
- **Native linking (`XLE`) & `MPF`:** `0 ERRORS, 0 WARNINGS` on all 3 executables (`SYS300.HELLOP`, `SYS300.CALLP` with separate `PROCEDURE PLUS`, `SYS300.R16P` with separate `PROCEDURE RADD`).
- **Native execution (`XTS`) exact outputs:**
  - `SYS300.HOUT`: `HELLO FROM DX10 FORTRAN`
  - `SYS300.COUT`: `CALL RESULT      7     12` (input `7` preserved, `12` returned via TI Appendix B `BLWP`/`F$RGMY`/`RTWP`)
  - `SYS300.R16OUT`:
    - `R16 CONST  -0.1000E+01  0.5000E+00 -0.3125E-01  0.1000E+03`
    - `R16 CALC    0.4900E+02  0.5250E+02` (TI radix-16 constants bit-exact with DNOS F78 1.3.0; `REAL FUNCTION RADD` returning in caller `R0..R1` via `*R13`)
- **Post-run SCI health:** `SVS SYS300` succeeded (`VOLUME NAME: SYS300`).
- **Protected originals verified untouched:** `uploads/SYS300-Y2K-prepatch.dsk.gz` and `uploads/ti990-10.rom` SHA-256 unchanged.
- **Host/helper regression suites:** `check_bootstrap.py` **167/167 PASS**, `test_radix16_oracle.py` **12/12 PASS**, `build_dx10.py` **9/9 PASS**, `CpuBoard` console helper tests **17/17 PASS**.

---

## 8. 133×133 Smoke Tests (`LIFE133` & `MANDEL`), `PF` to `LP01`, & GitHub Release Amendments (2026-12-30)

### 8.1 Additional Bugs Caught & Fixed (Commit `25168ea`)
9. **`FTNRT` 132->136 column line buffer:** Widened `LINEBF` from 132 to 136 bytes (`CLRLIN` `68` words, `PUTCH` limit `136`) to support full 133-column printer records (`133A1`) with `CFSEQ` `LOGICAL RECORD LENGTH = 134`.
10. **`FTNFP` `EDIV4` divisor MSB overflow:** When dividing by a radix-16 number whose top hex digit is `>= 8` (e.g., `3.0 / 132.0`, `BM0 = >8400`), `SLA R0,1` shifted bit 0 of `REM` out before comparing. Fixed by preshifting dividend `>>5`, divisor `>>1` (guaranteed `MSB=0`), and shifting `REM` left before compare (`3.0/132.0` -> `3F5D 1746`, exact).
11. **`FORTRAN3_DX10` `OPC6F` floating-point unary negate (`NEG R5` -> `SUB21F`):** Beard's original radix-100 codegen emitted two's-complement `NEG R5` (`>0505`) for `REAL*4`/`REAL*8` unary minus, corrupting TI radix-16 sign-magnitude exponents/fractions (exposed immediately by `CI = YMAX - DY*FLOAT(IY)` in `MANDEL`). Fixed by replacing `ABSLO1 SUB21` for types `03`/`04` with 4-word inline `ABSLO4 SUB21F` (`MOV R5,R5 / JEQ $+6 / AI R5,>8000`).

### 8.2 Verified 133×133 Smoke Tests & `PF` (`LP01`) Evidence
- **`SYS300.LIFE133` (Nakazoto B23/S24 1D Game of Life, seed 73, 133 cols × 133 rows):**
  - Native `DXFTN`, `XMA`, `XLE`: `0 ERRORS, 0 WARNINGS`.
  - Native `XTS`: completed in **0.8 s**.
  - Output (`SYS300.LIFOUT`): **133/133 rows exact character-for-character match** against `ti990-life/expected-500x133.txt[:133]`.
- **`SYS300.MANDEL` (Mandelbrot Set adapted from All Things Open F77 tutorial, 133 cols × 133 rows, TI radix-16 `REAL*4`):**
  - Native `DXFTN`, `XMA`, `XLE`: `0 ERRORS, 0 WARNINGS`.
  - Native `XTS`: completed in **8.6 s** (`sim990 -DSIM990_LP01_CANDIDATE -O2`).
  - Output (`SYS300.MNDLOT`): full vertically symmetric 133×133 ASCII Mandelbrot set with cardioid, period-2/3/4 bulbs, and filaments.
- **Native DX10 `PF` (`PRINT FILE`) to `LP01` (`print.out`, 49,647 bytes, SHA-256 `3eefcb254e35e357e14bf8e9e6aa6d8330bfb4732e0fecd62ecf505d106f9fa2`):**
  - Printed all 10 documents cleanly via `LP01` (CRU `>180`, IRQ `14`, `sim990` built with `-DSIM990_LP01_CANDIDATE`): `DXFTNM`, `DXFTNP`, `LIFEL`, `LIFEX`, `LIFEMP`, `LIFOUT`, `MNDLL`, `MNDLX`, `MNDLMP`, `MNDLOT`.
  - Post-run `SVS SYS300` confirmed continued healthy SCI operation.
  - LP01 async/sync note: `SIM990_LP01_CANDIDATE` uses `setvbuf(nfd, NULL, _IONBF, 0)` (1-byte `write()` per printed char), so host runs should point `a p >180 14` to an unsynced mount (`/mnt/unsynced` or `tmpfs`).

### 8.3 Standalone GitHub Repository & Disposable Media Record
- **GitHub repository:** `https://github.com/fredcwbr/FortranPortDX10` (alpha tag: `v0.1.0-alpha`).
- **Included disposable working disk image:** `media/sys300-dx10-fortran-working.dsk.gz` (2,430,081 bytes, SHA-256 `9da4ca7459ef01aab698db20690796e00d405bad1097f3f098f37c9a848261c2`).
  - **Status:** Working and usable disposable DX10 3.7.0 image containing linked `SYS300.DXFTN`, runtime objects, and all verified examples/listings/maps/outputs.
  - **Known media caveat:** Retains the **803 / 815 cylinder bug on `SVS`**, with **programmed ETA to solve after `2027-01-10`** in the **`SYS300-pristine` revision**.
- **Complete handback directory:** `co-scientist-outputs/DNOS FORTRAN merge path/DX10-FORTRAN-HANDBACK-20261230/`.
