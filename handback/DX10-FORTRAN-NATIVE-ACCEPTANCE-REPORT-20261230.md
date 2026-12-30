# DX10 FORTRAN Port — Native Acceptance Gate Checkpoint Report (2026-12-30)

**Project owner:** Frederico Carlos Wilhelms  
**Working environment:** Local Debian Linux `x86_64` (`6.1.0-22-amd64`), `gcc 14.2.0-19` (`-m32` multilib enabled), `clang 19.1.7`, `asm990 2.4.9`, `sim990 1.5.0` (TI-990/10A DX10 3.7.0) and `sim990 3.6.1` (TI-990/12 DNOS 1.3.0), Antigravity agent.  
**Repositories:**
- `fortran99` (`b_cosci_dx10_fortran`): HEAD `518c6d5` (on top of `049a973` and baseline `d05c579`) — local commits only, no remote push.
- `CpuBoard` (`b_cosci_dual_tiline`): clean at `d7af9b7`.

---

## 1. Gate Verdict: PASS (Initial Native DX10 Acceptance Gate + TI Radix-16 & REAL FUNCTION Gate)

All mandatory owner requirements for the initial native DX10 milestone have been implemented and verified **entirely inside DX10 3.7.0** on a disposable `SYS300` clone (original protected archives untouched):

1. **Width-consistent host bootstrap + genuine ILP32 parity:**
   - `port/dx10/check_bootstrap.py`: **167/167 PASS** across `gcc-O0`, `gcc-O2`, `clang-O2`, and `gcc-sanitized` (ASan/UBSan).
   - Genuine 32-bit ILP32 (`gcc -m32`) vs LP64 comparison: all 7 baseline `.x99` modules match **byte-for-byte** across LP64 fixed (`d05c579`), ILP32 fixed (`gcc -m32 -O2`), and unmodified original parent (`30471436` under `gcc -m32 -O0`), and remain byte-identical after adding `-pa` to `a99` (`049a973`).
2. **Native DX10 compiler hosting (`PROCEDURE FTNCOD` + `TASK DXFTN`):**
   - Replaced Geneve/MDOS host scaffolding (`FORTRAN6.A99`), fixed `>8A00`/`>F140`/`>F000` addresses, Geneve XOPs, and all 6 privileged `LIMI` instructions with pure DX10 `XOP @DXIOB,15` file/EOP SVCs (`DX10HOST.A99`, `DX10ENT.A99`, `FORTRAN5_DX10.A99`, `FTN7.A99`).
   - All mutable compiler state, workspaces, `SA1` (`>1800`) and `SA2` (`>2800`) caches live strictly in task-private `DSEG` and `CSEG 'FORT5'`.
   - Native DX10 `XLE` (`SDSLNK 3.6.0`) linked `SYS300.DXFTN` with **0 errors, 0 warnings** (`PROCEDURE FTNCOD`: `0000..7EFD`; `TASK DXFTN`: `7F00..C7F9`; total 51,194 bytes < 65,504-byte DX10 limit).
3. **TI-compatible calling convention & native XMA emission (`FORTRAN3_DX10.A99`, `XMA_EMIT.A99`, `FTNRT.A99`):**
   - Replaced Beard's private `CALL$` ABI with TI `0946260-9701` Appendix B calling convention (`BLWP @SUB / DATA N / DATA args` with low-bit `1` indirect tag, `BL @F$RGMY / DATA N / DATA D0+4 / PNAME`, `RTWP`, and caller `R0..R3` numeric function return via `*R13`, confirmed directly against DNOS FORT-78 1.3.0 objects).
   - Fixed upstream Beard TMS9900 division sign bug (`ANDI R2,>8000` -> `ANDI R1,>8000` in `SUB51`/`SUB54`).
   - Compiler emits native XMA (`SDSMAC`) assembly (`PSEG`/`DSEG`/`CSEG`/`DEF`/`REF`/`END`) directly inside DX10.
4. **Genuine TI radix-16 constants, arithmetic, and formatting (`RADIX16_SCSN.A99`, `FTNFP.A99`):**
   - Replaced Beard radix-100 constants with a 64-bit decimal-to-TI-radix-16 converter verified **12/12 bit-exact** against DNOS FORT-78 1.3.0 witnesses (`port/dx10/test_radix16_oracle.py`), and confirmed bit-exact emitted words (`>C110 0000`, `>4080 0000`, `>BF80 0000`, `>4264 0000`, `>4138 0000`) directly inside DX10-emitted `SYS300.R16A`.
   - Implemented TI radix-16 runtime (`FTNFP.A99`) with decimal round-to-nearest formatting (`R16FMT`).

---

## 2. Native DX10 End-to-End Execution Evidence

Every FORTRAN source below was compiled **inside DX10** via `XTS SYS300.DXFTN DXFTN`, assembled **inside DX10** via `XMA`, linked **inside DX10** via `XLE` (with independent `PROCEDURE` boundaries for `FTNRT`, `PLUS`, and `RADD`), mapped via `MPF`, and executed via `XTS`:

| Program | Units Compiled in DX10 | `XMA` | `XLE` + `MPF` Layout | Exact Native DX10 Output (`XTS`) |
| --- | --- | --- | --- | --- |
| `HELLO` | `SYS300.HELLO` | `0 err, 0 warn` | `P1 FTNRT` (`0000`, `0F68`), `T1 HELLO` (`0F80`) | `HELLO FROM DX10 FORTRAN` |
| `CALLER` + `PLUS` | `SYS300.CALLER`, `SYS300.PLUS` | `0 err, 0 warn` (each) | `P1 FTNRT` (`0000`), `P2 PLUS` (`0F80`), `T1 CALLER` (`0FC0`) | `CALL RESULT      7     12` (`I=7` preserved, `J=12` returned; guard `IF (I.NE.7.OR.J.NE.12) STOP 9` passed) |
| `R16DRV` + `RADD` | `SYS300.R16DRV`, `SYS300.RADD` | `0 err, 0 warn` (each) | `P1 FTNRT` (`0000`, `0F68`), `P2 RADD` (`0F80`, `0062`), `T1 R16DRV` (`1000`, `03A2`) | `R16 CONST  -0.1000E+01  0.5000E+00 -0.3125E-01  0.1000E+03`<br>`R16 CALC    0.4900E+02  0.5250E+02` |

Post-gate DX10 `SVS SYS300` succeeded (`VOLUME NAME: SYS300`), confirming healthy continued SCI operation. Full raw logical records, listings, XLE/MPF maps, and SHA-256 hashes are archived in `DX10-FORTRAN-NATIVE-GATE-EVIDENCE-20261230.json`.

---

## 3. Scope Boundaries & Known Follow-On Work (Explicitly Not Claimed Complete)

- **Not full FORTRAN 77 qualification or hardware/production sign-off:** This checkpoint proves the native DX10 compiler hosting, XMA assembly emission, TI Appendix B scalar/numeric calling convention (`SUBROUTINE` and numeric `FUNCTION`), separate `PROCEDURE` linking, and TI radix-16 `REAL*4` constants/arithmetic/formatting on simulated DX10 3.7.0.
- **`REAL*8` (`DOUBLE PRECISION`) arithmetic:** `RADIX16_SCSN.A99` parses and emits exact 56-bit TI radix-16 `REAL*8` constants (verified against DNOS `0.1D0` = `4019 9999 9999 999A`), whereas `FTNFP.A99`'s `DADD$`/`DSUB$`/`DMUL$`/`DDIV$` currently delegate to 32-bit radix-16 helpers pending a full 56-bit mantissa arithmetic pass.
- **Additional FORTRAN features pending follow-on increments:** Full `F`-format fixed-point layout (currently rendered via `E`-style scientific helper in `R16FMT`), formatted `READ` input scanning, unformatted/direct-access I/O, array I/O (`ARRYIO`), `CHARACTER*n` / `SAVE` extensions (note: DNOS FORT-78 1.3.0 itself does not support `CHARACTER*(*)` or `SAVE`), intrinsic math library (`SIN`/`COS`/`SQRT`/`EXP`/`ALOG`), and replay onto `sys300D-pristine` (exact step-by-step recipe recorded in `SYS300D-PRISTINE-REPLAY-LOG.md`).
