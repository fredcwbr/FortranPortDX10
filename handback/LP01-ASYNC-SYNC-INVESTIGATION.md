# LP01 Async/Sync Investigation in `CpuBoard/TMS99000` (`sim990`)

**Checked files:**
- `CpuBoard/TMS99000/software/ti990_os/sim990/simio.c` (lines 575–577, 981–986, 1161–1175)
- `CpuBoard/TMS99000/software/ti990_os/sim990/simlp01_candidate.h`
- `CpuBoard/TMS99000/software/ti990_os/sim990/LP01-VISIBILITY.md`
- `CpuBoard/TMS99000/software/ti990_os/sim990/LP01-CANDIDATE.md`
- `co-scientist-outputs/TI-990 SYS300 software catalog recovery/ASYNC-LP01-CORRECTION.md`

## Findings

1. **Why LP01 failed to print without `-DSIM990_LP01_CANDIDATE`:**
   - Default `sim990` builds do not include `simlp01_candidate.h`, which implements the per-device parallel latch/strobe/readiness/IRQ 14 handshake required by DX10 3.7.0 `LP01` at CRU `>0180`. Without `-DSIM990_LP01_CANDIDATE`, `PF` queued jobs stay `ACTIVE` indefinitely with 0 bytes written.
   - Rebuilding `sim990` with `-DSIM990_LP01_CANDIDATE -O2` immediately enabled full `PF` output on `LP01` (`49,647` bytes across all 10 FORTRAN/DX10 evidence reports).

2. **Root cause of the sync-filesystem slowdown (`setvbuf(..., _IONBF, 0)`):**
   - In `simio.c` lines 981–986 (when `SIM990_LP01_CANDIDATE` is defined), `attachit()` intentionally sets `setvbuf(nfd, NULL, _IONBF, 0)` on every real printer file so accepted printer bytes become visible immediately to external readers/spoolers without waiting for stdio's 4 KB buffer or `fclose()`.
   - Because stdio buffering is disabled (`_IONBF`), **every single printed character** sent by the TI-990 parallel strobe issues an individual **1-byte `write(2)` syscall** to the host file.
   - On a filesystem mounted with synchronous write semantics (`sync` / `dirsync` mount or inode flags), every 1-byte `write(2)` forces a storage commit, making multi-kilobyte `PF` print jobs orders of magnitude slower.
   - Directing `a p >180 14 <path>` to an **unsynced/async mount** (such as `/mnt/unsynced` on the host, or an in-memory `tmpfs` path like `/tmp/frtrnadapt-dx10-gate/print.out`) eliminates per-byte synchronous commit stalls while preserving immediate byte visibility for spoolers/collectors.
   - Note: In this sandboxed session, `/mnt/unsynced` was outside the sandbox mount namespace, while `/tmp/frtrnadapt-dx10-gate/print.out` resided on `tmpfs` (unsynced RAM filesystem), allowing all 49,647 bytes of `PF` output to complete at full speed. When running `sim990` directly on the host outside the sandbox, attach `a p >180 14 /mnt/unsynced/lp01.out` (using a fresh filename per run, since `sim990` opens printer paths with `"w"`).
