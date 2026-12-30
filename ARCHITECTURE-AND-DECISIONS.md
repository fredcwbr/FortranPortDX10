# Architecture, Adaptations, and Design Decisions

## 1. Compiler Hosting & DX10 Segmentation (`SYS300.DXFTN`)

Alan Beard's original compiler targeted the TI-99/4A and Geneve 9640 MDOS, relying on fixed memory addresses (`>8A00` for `FORTRAN5` shared data, `>F000`/`>F040`/`>F140` for MDOS/Geneve scaffolding), Geneve memory/video/file XOPs, and 6 privileged `LIMI` instructions (which trap in DX10 user mode).

In **FortranPortDX10**:
- **Zero fixed addresses, zero Geneve XOPs, zero `LIMI` instructions.**
- **Clean DX10 `PROCEDURE` + `TASK` separation** (verified via native `XLE` / `SDSLNK 3.6.0` and `MPF`):
  - **`PROCEDURE 1, FTNCOD`** (`>0000..>7EFE`, 32,510 bytes, shared read-only `PSEG`): `FORT1` (`27D4`), `FORT2` (`1C9A`), `FORT3` (`2CEA`), `FORT4` (`097A`), `FTN7` (`0032`), `DXHOST` (`041C`).
  - **`TASK 1, DXFTN`** (`>7F00..>C7FF`, 18,688 bytes, task-private read/write): `DXENT` (`000A` entry vector), `$DATA` of `FORT1` (`008E`), `FORT3` (`0198`), `DXHOST` (`40E8`: `DXWSP`, `HWS`, `DXIOB`, `DXEOP`, `DXBUF`, `SA1BUF` `>1800`, `SA2BUF` `>2800`), plus `COMMON FORT5` (`05EC`).
  - **Total logical footprint:** `51,200` bytes (comfortably inside DX10's `65,504`-byte logical task space).
- **LUNO convention (`DX10HOST.A99`):**
  - `>20`: optional command line file (defaults to `/OL22 /LL23 L21`).
  - `>21`: FORTRAN source input (Read-Only `>18`).
  - `>22`: emitted native XMA assembly source (Write).
  - `>23`: compiler listing output (Optional Write).
  - `>24` / `>25`: scratch overflow files 1 & 2 (Optional; in-memory `SA2` 10 KB cache handles typical units with zero disk spill).
  - `>26`: console/diagnostic stream (Optional Write).
  - `>27`: `INCLUDE` source input (Optional Read).

## 2. Additive `-pa` Mode in `a99`

To assemble Beard's complex `FORTRAN1`–`FORTRAN4` macro sources into DX10-linkable objects without rewriting 15,000 lines of macro syntax by hand, we added an **additive `-pa` flag** to `a99/Build/`:
- Preserves all existing `.x99` outputs byte-for-byte (`check_bootstrap.py` 167/167 PASS; ILP32 vs LP64 7/7 byte-identical).
- When `-pa` is selected, `a99` emits clean TI-990 XMA/SDSMAC assembly (`PSEG`, `DSEG`, `CSEG 'FORT5'`, `DEF`, `REF`, `DATA`) that `asm990 2.4.9` assembles cleanly with 0 errors.
- Key SDSMAC constraint honored: TI SDSMAC objects cannot express `REF + offset`, so `FORTRAN5_DX10.A99` uses `CSEG 'FORT5'` (yielding genuine `M` + `N` segment-relative linker tags).

## 3. TI-Compatible Calling Convention & Native XMA Code Emission

`FORTRAN3_DX10.A99` + `XMA_EMIT.A99` replaces Beard's private `CALL$` ABI and binary `.x99` output with native XMA (`SDSMAC`) source emission implementing TI `0946260-9701` Appendix B + DNOS FORT-78 1.3.0:
- **Main program prologue:**
  ```asm
  <NAME> DATA WSP,PSTART,0
  PSTART BLWP @F$XPRE
         DATA D0
         LI   R3,D0
         LI   R10,F$EXCT
  ```
- **Subprogram (`SUBROUTINE` / `FUNCTION`) prologue:**
  ```asm
         DSEG
  WSP    BSS  32
         DATA PNAME,PSTART,1
  D0     EQU  $
         ...
         PSEG
  <NAME> DATA WSP,PSTART
  PSTART BL   @F$RGMY
         DATA ><NARGS>
         DATA D0+>0004
  PNAME  TEXT '<NAME6>'
         LI   R3,D0
         LI   R10,F$EXCT
  ```
- **Call site (`XMATICL`):**
  ```asm
         BLWP @<SUB>
         DATA ><N>
         DATA <arg1>        ; even = direct, +1 = TI Appendix B indirect
         ...
         MOV  R0,R5         ; capture TI numeric FUNCTION return regs
         MOV  R1,R6
         MOV  R2,R7
         MOV  R3,R8
         LI   R3,D0         ; restore caller D0 base after 4-word return
  ```
- **Return (`XMARET`):**
  - `SUBROUTINE`: `RTWP`
  - `FUNCTION`: `MOV R5,*R13 / MOV R6,@2(R13) / MOV R7,@4(R13) / MOV R8,@6(R13) / RTWP`
- **Constant arguments:** collected in read-only `Cxxxx` literal pool at end of `PSEG`.
- **Symbolic labels:** derived from unique `SA1` roll offsets (`P<hex>`), eliminating backpatch relocation limits.

## 4. Genuine TI Radix-16 Floating Point (`RADIX16_SCSN.A99` & `FTNFP.A99`)

Replaced Beard's TI-99 radix-100 format completely with genuine **TI-990 Radix-16** (IBM-style excess-64 hex exponent, sign-magnitude bit 0 `>8000`, 24-bit `REAL*4` / 56-bit `REAL*8` normalized hex fraction, `+0.0` canonical zero):
- `RADIX16_SCSN.A99` parses decimal literals into a 64-bit unsigned binary mantissa with 80-bit `DIV 10` scaling and round-to-nearest packing, matching all **12/12 DNOS FORT-78 1.3.0 golden witnesses** bit-for-bit.
- `FORTRAN3_DX10` `OPC6F` uses 4-word inline sign-magnitude negate (`SUB21F`: `MOV R5,R5 / JEQ $+6 / AI R5,>8000`) for `REAL*4`/`REAL*8`, never two's-complement `NEG R5`.
- `FTNFP.A99` implements `AADD$`, `ASUB$`, `AMUL$`, `ADIV$`, `ACMP$`, `CADD$`..`CNEG$`, integer/float conversions, and rounded `R16FMT` formatting in a dedicated `BLWP` workspace `FPWSP` (preserving caller `R3` and `R10`).

## 5. Runtime I/O (`FTNRT.A99`)

- `F$EXCT` (`BLWP *R10`) decodes Beard's `STARTI` (`>08`), `SCLRIO` (`>0A`), `STOPIO` (`>06`), `ARRYIO` (`>0C`), and `CHARIO` (`>10`) packets.
- Maps FORTRAN unit `U` (`0..15`, where `*` = `0`) to DX10 LUNO `>20 + U` (default output on LUNO `>20`).
- `LINEBF` is `136` bytes wide to support full 133-column TI-810 / `LP01` reports (`133A1` into `CFSEQ` `LOGICAL RECORD LENGTH = 134`).
