# Media Notes — `sys300-dx10-fortran-working.dsk.gz`

- **File:** `media/sys300-dx10-fortran-working.dsk.gz`
- **Compressed size:** `2,430,081` bytes (~2.3 MiB)
- **Uncompressed size:** `238,253,328` bytes (DS300 disk image)
- **Compressed SHA-256:** `9da4ca7459ef01aab698db20690796e00d405bad1097f3f098f37c9a848261c2`

## Status & Usage Policy

1. **Working and usable disposable image:**  
   This disk image is a **working and usable disposable DX10 3.7.0 image** derived from a disposable copy of `SYS300-Y2K-prepatch.dsk.gz` (original protected archives remain completely untouched). It boots directly under `sim990` (`-m 10A -s 512K -r ti990-10.rom`) and already contains:
   - Linked native compiler `SYS300.DXFTN` (`PROCEDURE FTNCOD` + `TASK DXFTN`) + `XLE`/`MPF` maps (`SYS300.DXFTNM`, `SYS300.DXFTNP`)
   - Compiler & runtime SDSMAC object files (`FORT1O`..`FORT4O`, `FTN7O`, `DXHOSTO`, `DXENTO`, `FTNRTO`, `FTNFPO`)
   - All 7 verified FORTRAN sources, DX10-emitted XMA assembly, `XMA` listings, `XLE`/`MPF` maps, linked executables, and output files (`HELLO`, `CALLER`+`PLUS`, `R16DRV`+`RADD`, `LIFE133`, `MANDEL`).

2. **Known 803 / 815 Cylinder Bug on `SVS`:**  
   This image retains the known **803 / 815 cylinder geometry bug reported on `SVS`**. It does **not** block booting, compiling, assembling, linking, running, or `LP01` printing on this disposable working image.  
   - **Programmed ETA to solve:** **after `2027-01-10`**, together with the clean **`SYS300-pristine` revision**.
   - Every modification and replay command required to reproduce the full compiler and runtime cleanly on `SYS300-pristine` is recorded in [`../handback/SYS300D-PRISTINE-REPLAY-LOG.md`](../handback/SYS300D-PRISTINE-REPLAY-LOG.md).

3. **Recommended `sim990` launch configuration (`LP01` unsynced):**
   Build `sim990` with `-DSIM990_LP01_CANDIDATE -O2` and point `LP01` (`a p >180 14`) to an unsynced filesystem (e.g., `/mnt/unsynced/lp01.out` or `/tmp/lp01.out`):
   ```text
   a v0/u >100 10 24000
   a v1/u >120 10 24001
   a v2/u >140 10 24002
   a v3/u >160 10 24003
   a t0 >F980 11 NULL
   a m0 >F880 9 NULL
   a p >180 14 /mnt/unsynced/lp01.out
   a d0 >F800 13 working.dsk
   ```
