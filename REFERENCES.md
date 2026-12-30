# References

1. **Texas Instruments — Model 990 Computer FORTRAN Programmer's Reference Manual (`0946260-9701`, May 1979):**
   - Pages 2-7..2-9 (26–28): TI Model 990 Radix-16 `REAL*4`, `REAL*8`, and `COMPLEX*8` internal representation.
   - Appendix B (pages 165–170): Subprogram calling convention (`BLWP @SUB / DATA N / DATA args` with low-bit `1` indirect flag, `BL @F$RGMY / DATA N / DATA D0+4 / PNAME`, 3-word traceback, `RTWP`).
2. **Texas Instruments — DX10 Operating System Application Programming Guide (`946250-9703` / `DX10_Vol3_ApplicationProgrammingGuide_Jan85.pdf`):**
   - Chapters 2–3 & 10 (Table 10-1, Figure 10-1): `PROCEDURE`/`TASK` segmentation (`65,504`-byte logical limit), File I/O SVCs (`XOP @IOB,15`, subopcodes `>00` OPEN, `>01` CLOSE, `>02` CLOSE+EOF, `>09` READ ASCII, `>0B` WRITE ASCII, `>0E` REWIND), and End-of-Program SVC (`>16`).
3. **Texas Instruments — DNOS FORT-78 1.3.0 Oracle Measurements (`sim990 3.6.1`, TI-990/12):**
   - Direct object & listing measurements (`USERS.ABI1O`, `USERS.NUM2O`) establishing numeric `FUNCTION` return registers (`*R13` -> caller `R0..R3`), named `COMMON` in `CSEG`, lack of `CHARACTER*(*)`/`SAVE` in F78 1.3.0, and 12 bit-exact TI radix-16 golden witnesses.
4. **Alan Beard — `fortran99` (TMS9900 / TI-99/4A / Geneve 9640 FORTRAN Compiler & `a99` Assembler):**
   - Baseline handover commit `d05c57956e46ef559d5ba9accdc910f728139bf3` (parent `304714361844cf35c9d28038d27f15bd0337b388`), branch `b_cosci_dx10_fortran`.
5. **Nakazoto — 1D Game of Life (`1DLIFE.BAS`, B23/S24 radius-2 cellular automaton):**
   - [https://github.com/Nakazoto/CenturionComputer/blob/main/Software/New%20Software/1DLIFE.BAS](https://github.com/Nakazoto/CenturionComputer/blob/main/Software/New%20Software/1DLIFE.BAS) (pinned commit `7517b596ece82c5e3b2febe16bcc8c364a7f52ea`).
   - 133-column deterministic seed-73 reference: `ti990-life/expected-500x133.txt` (first 133 rows included in `tests/expected-life133.txt`).
6. **All Things Open — FORTRAN 77 Mandelbrot Set Tutorial:**
   - [https://allthingsopen.org/articles/fortran-77-mandelbrot-set-ppm-tutorial](https://allthingsopen.org/articles/fortran-77-mandelbrot-set-ppm-tutorial) (*"Retroprogramming with FORTRAN 77: Generate the Mandelbrot Set from scratch"*), adapted here to 133×133 ASCII line-printer rendering in TI radix-16 `REAL*4`.
7. **Dave Pitts — `sim990` & `asm990` (TI-990 Simulator and SDSMAC Cross-Assembler):**
   - Maintained `CpuBoard` branch `b_cosci_dual_tiline` (`d7af9b7`), including `SIM990_LP01_CANDIDATE` (`simlp01_candidate.h`, `LP01-VISIBILITY.md`) and `asm990 2.4.9`.
