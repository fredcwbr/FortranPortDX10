#!/usr/bin/env python3
import sys, time
from pathlib import Path
sys.path.insert(0, '/tmp/frtrnadapt-dx10-gate')
from stage1_import_link import DX10Session, build_tap, WORK, EXE, ROM
from stage2_link_dxftn import wait_bg
from stage3_compile_gate import run_dxftn
from stage3b_relink_and_compile import release_luno
from stage4_full_native_gate import run_xma, run_xle, run_mpf
from stage6_life_mandel_pf import run_xts_134
from stage6b_mandel_and_pf import run_pf_wait
sys.path.insert(0, '/home/fredcw/co-scientist/FrtrnAdapt/.handover/session-tmp/dnos-fortran-20261230')
sys.path.insert(0, '/home/fredcw/co-scientist/FrtrnAdapt/co-scientist-outputs/TI-990 SYS300 software catalog recovery/sys300-catalog')
import readseq
from catalog import Disk

REPRO = Path('/tmp/frtrnadapt-repro-build')

def main():
    pout = WORK / 'print.out'
    if pout.exists():
        pout.unlink()

    nrec = build_tap(WORK / 'update6.tap', [
        ('SYS300.FORT3O', REPRO / 'fortran3.obj'),
    ], ['EBATCH'])
    print(f'Built update6.tap ({nrec} records)', flush=True)

    s = DX10Session(WORK, EXE, ROM, port=24994, tape='update6.tap')
    try:
        s.send(b'b d0\n', monitor=True, delay=0.4)
        s.wait_raw(lambda b: b'SYSTEM IPL' in b, seconds=20)
        s.send(b'\x1b[21~', delay=0.2); s.send(b'!', delay=0.6)
        s.command('IDT', 'INITIALIZE DATE AND TIME')
        s.fields(['1989', 'DEC', '30', '12', '0'])
        s.pump(0.5)
        print('IDT OK', flush=True)

        # 1. Import updated FORT3O (with TI radix-16 SUB21F unary negate!) & relink DXFTN
        s.command('XB', 'EXECUTE BATCH')
        s.fields(['MT01', 'SYS300.UPD6LG'])
        s.pump(0.5)
        txt = wait_bg(s, timeout=90)
        print('[XB update6]:', [l.strip() for l in txt.splitlines() if l.strip()], flush=True)
        run_xle(s, 'SYS300.DXFTNK', 'SYS300.DXFTN', 'SYS300.DXFTNM', 'DXFTN')
        run_mpf(s, 'SYS300.DXFTN',  'SYS300.DXFTNP', 'DXFTN')

        # 2. Recompile, reassemble, relink, and execute MANDEL natively in DX10!
        run_dxftn(s, 'SYS300.MANDEL', 'SYS300.MNDLA', 'SYS300.MNDLL', 'SYS300.MNDLCR', 'MANDEL')
        for l in ['21','22','23','24','25','26']: release_luno(s, l)
        run_xma(s, 'SYS300.MNDLA',  'SYS300.MNDLO',  'SYS300.MNDLM',  'MANDEL')
        run_xle(s, 'SYS300.MANDLK', 'SYS300.MANDLP', 'SYS300.MNDLX',  'MANDEL')
        run_mpf(s, 'SYS300.MANDLP', 'SYS300.MNDLMP', 'MANDEL')
        run_xts_134(s, 'SYS300.MANDLP', 'MANDEL', 'SYS300.MNDLOT', 'MANDEL', timeout=300)

        # 3. PF ALL results, compiler listings, and memory maps to LP01!
        for path, tag in [
            ('SYS300.DXFTNM', 'DXFTN-XLE-MAP'),
            ('SYS300.DXFTNP', 'DXFTN-MPF-MAP'),
            ('SYS300.LIFEL',  'LIFE133-FTN-LST'),
            ('SYS300.LIFEX',  'LIFE133-XLE-MAP'),
            ('SYS300.LIFEMP', 'LIFE133-MPF-MAP'),
            ('SYS300.LIFOUT', 'LIFE133-133x133'),
            ('SYS300.MNDLL',  'MANDEL-FTN-LST'),
            ('SYS300.MNDLX',  'MANDEL-XLE-MAP'),
            ('SYS300.MNDLMP', 'MANDEL-MPF-MAP'),
            ('SYS300.MNDLOT', 'MANDEL-133x133'),
        ]:
            run_pf_wait(s, path, tag, pout, timeout=60)

        # Post-run SVS health check
        off = len(s.raw)
        s.command('SVS', 'SHOW VOLUME STATUS')
        s.fields(['SYS300', '', 'ST01', 'NO'])
        s.wait_raw(lambda b: b'VOLUME NAME: SYS300' in b, offset=off, seconds=15)
        print('[POST-STAGE6C SVS OK]: True', flush=True)
    finally:
        s.close()

    # Preview crisp 133x133 Mandelbrot!
    d = Disk((WORK / 'working.dsk').read_bytes()); d.walk()
    mnd_recs = [r.decode('latin1','replace').rstrip() for r in readseq.records(d, 'SYS300.MNDLOT')]
    while mnd_recs and mnd_recs[-1] == '' and len(mnd_recs) > 133:
        mnd_recs.pop()
    print(f'MANDEL rows: {len(mnd_recs)} (every 4th row preview):')
    for i in range(0, min(133, len(mnd_recs)), 4):
        print(f'{i+1:3d}: {mnd_recs[i][:133]}')
    print(f'FINAL LP01 print.out size: {pout.stat().st_size if pout.exists() else 0} bytes')

if __name__ == '__main__':
    main()
