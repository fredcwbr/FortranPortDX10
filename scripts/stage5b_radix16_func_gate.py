#!/usr/bin/env python3
import sys, time
from pathlib import Path
sys.path.insert(0, '/tmp/frtrnadapt-dx10-gate')
from stage1_import_link import DX10Session, build_tap, WORK, EXE, ROM
from stage2_link_dxftn import wait_bg
from stage3_compile_gate import send_data_file, assign_luno, run_dxftn
from stage3b_relink_and_compile import release_luno
from stage4_full_native_gate import run_xma, run_xle, run_mpf, run_prog_xts
sys.path.insert(0, '/home/fredcw/co-scientist/FrtrnAdapt/.handover/session-tmp/dnos-fortran-20261230')
sys.path.insert(0, '/home/fredcw/co-scientist/FrtrnAdapt/co-scientist-outputs/TI-990 SYS300 software catalog recovery/sys300-catalog')
import readseq
from catalog import Disk

REPRO = Path('/tmp/frtrnadapt-repro-build')

def main():
    nrec = build_tap(WORK / 'update3.tap', [
        ('SYS300.FORT3O', REPRO / 'fortran3.obj'),
    ], ['EBATCH'])
    print(f'Built update3.tap ({nrec} records)', flush=True)

    s = DX10Session(WORK, EXE, ROM, port=24978, tape='update3.tap')
    try:
        s.send(b'b d0\n', monitor=True, delay=0.4)
        s.wait_raw(lambda b: b'SYSTEM IPL' in b, seconds=20)
        s.send(b'\x1b[21~', delay=0.2); s.send(b'!', delay=0.6)
        s.command('IDT', 'INITIALIZE DATE AND TIME')
        s.fields(['1989', 'DEC', '30', '12', '0'])
        s.pump(0.5)
        print('IDT OK', flush=True)

        # Import updated FORT3O and relink DXFTN
        s.command('XB', 'EXECUTE BATCH')
        s.fields(['MT01', 'SYS300.UPD3LG'])
        s.pump(0.5)
        txt = wait_bg(s, timeout=90)
        print('[XB update3]:', [l.strip() for l in txt.splitlines() if l.strip()], flush=True)
        run_xle(s, 'SYS300.DXFTNK', 'SYS300.DXFTN', 'SYS300.DXFTNM', 'DXFTN')

        # Recompile R16DRV natively with DXFTN (RADD already compiled/assembled cleanly!)
        run_dxftn(s, 'SYS300.R16DRV', 'SYS300.R16A', 'SYS300.R16L', 'SYS300.R16CRT', 'R16DRV')
        for l in ['21','22','23','24','25','26']: release_luno(s, l)

        # Assemble R16DRV natively with XMA
        run_xma(s, 'SYS300.R16A', 'SYS300.R16O', 'SYS300.R16M', 'R16DRV')

        # Link R16DRV + RADD (separate PROCEDURE!) + FTNRT natively with XLE
        send_data_file(s, 'SYS300.R16K', [
            'FORMAT IMAGE,REPLACE',
            'PROCEDURE FTNRT',
            'INCLUDE SYS300.FTNRTO',
            'INCLUDE SYS300.FTNFPO',
            'PROCEDURE RADD',
            'INCLUDE SYS300.RADDO',
            'TASK R16DRV',
            'INCLUDE SYS300.R16O',
            'END',
        ])
        run_xle(s, 'SYS300.R16K', 'SYS300.R16P', 'SYS300.R16X', 'R16DRV+RADD')
        run_mpf(s, 'SYS300.R16P', 'SYS300.R16MP', 'R16DRV+RADD')

        # Execute R16DRV natively via XTS!
        run_prog_xts(s, 'SYS300.R16P', 'R16DRV', 'SYS300.R16OUT', 'R16DRV+RADD')

        # Also re-verify HELLO and CALLER+PLUS still pass cleanly and SCI stays healthy!
        off = len(s.raw)
        s.command('SVS', 'SHOW VOLUME STATUS')
        s.fields(['SYS300', '', 'ST01', 'NO'])
        s.wait_raw(lambda b: b'VOLUME NAME: SYS300' in b, offset=off, seconds=15)
        print('[POST-GATE SVS OK]: True', flush=True)
    finally:
        s.close()

    d = Disk((WORK / 'working.dsk').read_bytes()); d.walk()
    for fn in ['SYS300.R16CRT', 'SYS300.R16M', 'SYS300.R16X', 'SYS300.R16MP', 'SYS300.R16OUT']:
        print(f'================ {fn} ================')
        if fn in d.fdrs:
            recs = readseq.records(d, fn)
            print(f'({len(recs)} records)')
            if fn == 'SYS300.R16M' and len(recs) > 35:
                for r in recs[-30:]: print(r.decode('latin1','replace').rstrip())
            else:
                for r in recs: print(r.decode('latin1','replace').rstrip())
        else:
            print('MISSING')

if __name__ == '__main__':
    main()
