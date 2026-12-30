#!/usr/bin/env python3
import sys, time
from pathlib import Path
sys.path.insert(0, '/tmp/frtrnadapt-dx10-gate')
from stage1_import_link import DX10Session, build_tap, WORK, EXE, ROM
from stage2_link_dxftn import wait_bg
from stage4_full_native_gate import run_xle, run_mpf, run_prog_xts
sys.path.insert(0, '/home/fredcw/co-scientist/FrtrnAdapt/.handover/session-tmp/dnos-fortran-20261230')
sys.path.insert(0, '/home/fredcw/co-scientist/FrtrnAdapt/co-scientist-outputs/TI-990 SYS300 software catalog recovery/sys300-catalog')
import readseq
from catalog import Disk

REPRO = Path('/tmp/frtrnadapt-repro-build')

def main():
    nrec = build_tap(WORK / 'update4.tap', [
        ('SYS300.FTNFPO', REPRO / 'ftnfp.obj'),
    ], ['EBATCH'])
    print(f'Built update4.tap ({nrec} records)', flush=True)

    s = DX10Session(WORK, EXE, ROM, port=24982, tape='update4.tap')
    try:
        s.send(b'b d0\n', monitor=True, delay=0.4)
        s.wait_raw(lambda b: b'SYSTEM IPL' in b, seconds=20)
        s.send(b'\x1b[21~', delay=0.2); s.send(b'!', delay=0.6)
        s.command('IDT', 'INITIALIZE DATE AND TIME')
        s.fields(['1989', 'DEC', '30', '12', '0'])
        s.pump(0.5)
        print('IDT OK', flush=True)

        # Import updated FTNFPO
        s.command('XB', 'EXECUTE BATCH')
        s.fields(['MT01', 'SYS300.UPD4LG'])
        s.pump(0.5)
        txt = wait_bg(s, timeout=90)
        print('[XB update4]:', [l.strip() for l in txt.splitlines() if l.strip()], flush=True)

        # Relink all 3 programs against updated FTNFPO and map with MPF
        run_xle(s, 'SYS300.HELLOK', 'SYS300.HELLOP', 'SYS300.HELLOX', 'HELLO')
        run_mpf(s, 'SYS300.HELLOP', 'SYS300.HELLMP', 'HELLO')
        run_xle(s, 'SYS300.CALLK',  'SYS300.CALLP',  'SYS300.CALLX',  'CALLER+PLUS')
        run_mpf(s, 'SYS300.CALLP',  'SYS300.CALLMP', 'CALLER+PLUS')
        run_xle(s, 'SYS300.R16K',   'SYS300.R16P',   'SYS300.R16X',   'R16DRV+RADD')
        run_mpf(s, 'SYS300.R16P',   'SYS300.R16MP',  'R16DRV+RADD')

        # Execute all 3 programs natively via DX10 XTS!
        run_prog_xts(s, 'SYS300.HELLOP', 'HELLO',  'SYS300.HOUT',   'HELLO')
        run_prog_xts(s, 'SYS300.CALLP',  'CALLER', 'SYS300.COUT',   'CALLER+PLUS')
        run_prog_xts(s, 'SYS300.R16P',   'R16DRV', 'SYS300.R16OUT', 'R16DRV+RADD')

        # Post-run SCI health check: SVS
        off = len(s.raw)
        s.command('SVS', 'SHOW VOLUME STATUS')
        s.fields(['SYS300', '', 'ST01', 'NO'])
        s.wait_raw(lambda b: b'VOLUME NAME: SYS300' in b, offset=off, seconds=15)
        print('[POST-GATE SVS OK]: True', flush=True)
    finally:
        s.close()

    d = Disk((WORK / 'working.dsk').read_bytes()); d.walk()
    for fn in ['SYS300.R16X', 'SYS300.R16MP', 'SYS300.HOUT', 'SYS300.COUT', 'SYS300.R16OUT']:
        print(f'================ {fn} ================')
        if fn in d.fdrs:
            recs = readseq.records(d, fn)
            print(f'({len(recs)} records)')
            for r in recs:
                print(r.decode('latin1', 'replace').rstrip())
        else:
            print('MISSING')

if __name__ == '__main__':
    main()
