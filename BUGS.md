# Bugs Caught, Fixed, and Known Alpha Limitations

## 1. Bugs Caught & Fixed During Bring-Up (11 Total)

1. **Upstream Beard TMS9900 division sign bug (`FORTRAN3_DX10.A99`, `SUB51`/`SUB54`):**
   - Original `TMS9995=0` code tested `ANDI R2,>8000` (after `ABS R2`, always 0!) instead of `ANDI R1,>8000` (the XORed sign). Fixed so negative integer division returns the right sign.
2. **DX10 SCI batch & LUNO lifecycle:**
   - DX10 3.7.0 batch execution is `XB` (not `BS`); batch tapes must end with `EBATCH`; background tasks (`XB`, `XMA`, `XLE`) synchronize via `WAIT` until `== FOREGROUND COMMAND EXECUTING ==` clears; reassigned LUNOs require `RL` before `AL`.
3. **Beard `MOVNAM` command-line option syntax (`DX10HOST.A99`):**
   - `MOVNAM` expects no space between `/O` and filename; `/O L22 /L L23 L21` triggered duplicate-input `OSTERR`. Fixed `DEFCMD` to `/OL22 /LL23 L21`.
4. **`DX10HOST` `CTOPEN` LUNO `>26` lifecycle:**
   - Lazily opened console LUNO `>26` must be reused by `COPFI$(6)` (preventing double-open error) and closed via `CLOSE+EOF` (`>0226`) in `CMENU$`.
5. **`CLRIOB` / `CLRRTB` `R1` register clobber & read-only `PSEG` `EOP` (`DX10HOST.A99`, `FTNRT.A99`):**
   - Caught via `sim990` hardware CPU trace (`t 0`): clearing the 8-word SVC block used `R1`, zeroing `R1` (caller buffer pointer in `ECMDST`) and trapping at `>FFFF`. Fixed by using `R12` and moving `DXEOP`/`RTEOP` into writable `DSEG`.
6. **`XMACLR` / `XMACP6` save-slot aliasing (`FORTRAN3_DX10.A99`, `XMA_EMIT.A99`):**
   - `XMACLR` saved `R1` into `XMASV2`, overwriting `XMASPR`'s saved argument count and causing `PLUS(A,B)` to emit `DATA >0000` instead of `DATA >0002`. Fixed with dedicated leaf save slots `XMASVC..XMASVF`, plus `LI R3,D0` restore after 4-word function calls.
7. **`FTNRT` `DOSTRT` / `KXLA` bit-rotation wrap-around (`FTNRT.A99`):**
   - `SRC R4,14` / `SRC R4,15` rotated the `WRITE` bit (`>8000`) into parameter 7 (`ORD`), consuming an extra caller instruction word. Fixed with zero-filling `SLA R4,2` / `SLA R4,1`.
8. **`FORTRAN3_DX10` `GENAD2` `PGSPRT` exclusive-bound off-by-one:**
   - `PGSPRT` is the exclusive lower bound of `RGSPRO` (and the last word of `RCONST`). `JL GENA2P` misclassified the last constant (`52.6` in `R16DRV`) as external subprogram `H96000` and let `M39CVR` clobber `R3`. Fixed to `JLE GENA2P` and preserved `R3`.
9. **`FTNFP` `UNPK4` missing `R11` save, `M32X10` zero-carry guard, and `R16FMT` rounding:**
   - `UNPK4` called `BL @UNP1` without saving `R11` (infinite loop on first `AMUL$`); `M32X10` shifted right even when `R2==0`; `R16FMT` truncated decimal digits (`-0.0999E+01`, `0.5249E+02`). All fixed (`-0.1000E+01`, `0.5250E+02`).
10. **`FTNFP` `EDIV4` divisor MSB overflow & `FTNRT` 132->136 column buffer:**
    - Dividing by a radix-16 divisor with top hex digit `>= 8` (`3.0 / 132.0`, `BM0 = >8400`) shifted bit 0 of `REM` out before comparison. Fixed by preshifting `A >> 5` and `B >> 1` (`MSB=0`) and shifting `REM` left before compare. Widened `LINEBF` from 132 to 136 bytes for 133-column printer records.
11. **`FORTRAN3_DX10` `OPC6F` radix-16 unary negate (`NEG R5` -> `SUB21F`):**
    - Exposed by `MANDEL` (`CI = YMAX - DY*FLOAT(IY)`): Beard emitted two's-complement `NEG R5` (`>0505`) for `REAL*4`/`REAL*8`, corrupting sign-magnitude exponents/fractions. Replaced with 4-word `SUB21F` (`MOV R5,R5 / JEQ $+6 / AI R5,>8000`).

---

## 2. Known Alpha Limitations & Planned Follow-Ons

- **Disposable `.dsk.gz` 803 / 815 cylinder `SVS` bug:**
  - The included `media/sys300-dx10-fortran-working.dsk.gz` is a **working and usable disposable image** that retains the known **803 / 815 cylinder bug on `SVS`**.
  - **Programmed ETA to resolve:** after **`2027-01-10`**, with the **`SYS300-pristine` revision** (see `media/MEDIA-NOTES.md` and `handback/SYS300D-PRISTINE-REPLAY-LOG.md`).
- **`REAL*8` (`DOUBLE PRECISION`) arithmetic:**
  - `RADIX16_SCSN.A99` parses and emits exact 56-bit TI radix-16 `REAL*8` constants (verified bit-exact against DNOS `0.1D0`), while `FTNFP.A99`'s `DADD$`/`DSUB$`/`DMUL$`/`DDIV$` currently delegate to 32-bit radix-16 helpers pending full 56-bit mantissa arithmetic.
- **Formatting & I/O coverage:**
  - `R16FMT` currently renders `Fw.d` via its `Ew.d` scientific formatter; true fixed-point `Fw.d`, formatted `READ` input scanning, unformatted/direct-access I/O, and full `ARRYIO` remain follow-on work.
- **Math intrinsics & F77 language coverage:**
  - Transcendental intrinsics (`SIN`, `COS`, `SQRT`, `EXP`, `ALOG`, `ATAN`) and `CHARACTER*n` / `SAVE` extensions (note: DNOS FORT-78 1.3.0 itself lacks `CHARACTER*(*)` and `SAVE`) are not yet part of `v0.1.0-alpha`.
- **LP01 host sync behavior:**
  - `sim990` built with `-DSIM990_LP01_CANDIDATE` uses `_IONBF` (1-byte `write()` per printed char); attach `a p >180 14` to an unsynced mount (`/mnt/unsynced` or `tmpfs`) to avoid synchronous-disk per-byte stalls (see `handback/LP01-ASYNC-SYNC-INVESTIGATION.md`).
