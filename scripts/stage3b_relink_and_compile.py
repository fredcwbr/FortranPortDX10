#!/usr/bin/env python3
import sys, time
from pathlib import Path
sys.path.insert(0, '/tmp/frtrnadapt-dx10-gate')
from stage1_import_link import DX10Session, build_tap, WORK, EXE, ROM, OBJ_DIR
from stage2_link_dxftn import wait_bg
from stage3_compile_gate import send_data_file, assign_luno, run_dxftn
sys.path.insert(0, '/home/fredcw/co-scientist/FrtrnAdapt/.handover/session-tmp/dnos-fortran-20261230')
sys.path.insert(0, '/home/fredcw/co-scientist/FrtrnAdapt/co-scientist-outputs/TI-990 SYS300 software catalog recovery/sys300-catalog')
import readseq
from catalog import Disk

def release_luno(s, luno_hex):
    s.command('RL', 'RELEASE LUNO')
    s.fields([f'>{luno_hex}'])
    s.pump(0.3)

def main():
    nrec = build_tap(WORK / 'update.tap', [
        ('SYS300.DXHOSTO', OBJ_DIR / 'dx10host.obj'),
        ('SYS300.FTNRTO',  OBJ_DIR / 'ftnrt.obj'),
    ], ['EBATCH'])
    print(f'Built update.tap ({nrec} records)', flush=True)

    s = DX10Session(WORK, EXE, ROM, port=24950, tape='update.tap')
    try:
        s.send(b'b d0\n', monitor=True, delay=0.4)
        s.wait_raw(lambda b: b'SYSTEM IPL' in b, seconds=20)
        s.send(b'\x1b[21~', delay=0.2); s.send(b'!', delay=0.6)
        s.command('IDT', 'INITIALIZE DATE AND TIME')
        s.fields(['1989', 'DEC', '30', '12', '0'])
        s.pump(0.5)
        print('IDT OK', flush=True)

        # Import updated DXHOSTO
        s.command('XB', 'EXECUTE BATCH')
        s.fields(['MT01', 'SYS300.UPDLOG'])
        s.pump(0.5)
        txt = wait_bg(s, timeout=60)
        print('XB update:', [l.strip() for l in txt.splitlines() if l.strip()], flush=True)

        # Relink DXFTN
        s.command('XLE', 'EXECUTE LINKAGE EDITOR')
        s.fields(['SYS300.DXFTNK', 'SYS300.DXFTN', 'SYS300.DXFTNM', '80', '59'])
        s.pump(0.5)
        txt = wait_bg(s, timeout=120)
        print('XLE relink:', [l.strip() for l in txt.splitlines() if l.strip()], flush=True)

        # Compile HELLO
        run_dxftn(s, 'SYS300.HELLO', 'SYS300.HELLOA', 'SYS300.HELLOL', 'SYS300.HCRT', 'HELLO')
        for l in ['21','22','23','24','25','26']:
            release_luno(s, l)
        # Compile CALLER
        run_dxftn(s, 'SYS300.CALLER', 'SYS300.CALLRA', 'SYS300.CALLRL', 'SYS300.CCRT', 'CALLER')
        for l in ['21','22','23','24','25','26']:
            release_luno(s, l)
        # Compile PLUS
        run_dxftn(s, 'SYS300.PLUS', 'SYS300.PLUSA', 'SYS300.PLUSL', 'SYS300.PCRT', 'PLUS')
    finally:
        s.close()

    d = Disk((WORK / 'working.dsk').read_bytes()); d.walk()
    for fn in ['SYS300.HCRT', 'SYS300.HELLOL', 'SYS300.HELLOA',
               'SYS300.CCRT', 'SYS300.CALLRL', 'SYS300.CALLRA',
               'SYS300.PCRT', 'SYS300.PLUSL',  'SYS300.PLUSA']:
        print(f'================ {fn} ================')
        if fn in d.fdrs:
            recs = readseq.records(d, fn)
            print(f'({len(recs)} records)')
            for r in recs[:80]:
                print(r.decode('latin1', 'replace').rstrip())
            if len(recs) > 80:
                print(f'... ({len(recs)-80} more) ...')
                for r in recs[-20:]:
                    print(r.decode('latin1', 'replace').rstrip())
        else:
            print('MISSING')

if __name__ == '__main__':
    main()
