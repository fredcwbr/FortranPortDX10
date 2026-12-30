#!/usr/bin/env python3
import sys, time
from pathlib import Path
sys.path.insert(0, '/tmp/frtrnadapt-dx10-gate')
from stage1_import_link import DX10Session, build_tap, WORK, EXE, ROM
from stage2_link_dxftn import wait_bg
from stage3_compile_gate import send_data_file, assign_luno, run_dxftn
from stage3b_relink_and_compile import release_luno
from stage4_full_native_gate import run_xma, run_xle, run_mpf
sys.path.insert(0, '/home/fredcw/co-scientist/FrtrnAdapt/.handover/session-tmp/dnos-fortran-20261230')
sys.path.insert(0, '/home/fredcw/co-scientist/FrtrnAdapt/co-scientist-outputs/TI-990 SYS300 software catalog recovery/sys300-catalog')
import readseq
from catalog import Disk

REPRO = Path('/tmp/frtrnadapt-repro-build')
EXDIR = Path('/home/fredcw/co-scientist/FrtrnAdapt/co-scientist-outputs/Fortran compiler for TMS9900 and TI990/fortran99/port/dx10/examples')
REF_LIFE = Path("/home/fredcw/co-scientist/FrtrnAdapt/co-scientist-outputs/1D Conway's Game of Life algorithm verification/ti990-life/expected-500x133.txt")

def create_seq134(s, path):
    # Delete first if exists (ignore errors via DF or just CFSEQ)
    s.command('DF', 'DELETE FILE')
    s.fields([path])
    s.pump(0.4)
    s.command('CFSEQ', 'CREATE SEQUENTIAL FILE')
    s.fields([path, '134', '', '30', '15', 'YES', 'NO', 'NO'])
    s.pump(0.6)

def run_xts_134(s, img, task, out_file, tag, timeout=180):
    create_seq134(s, out_file)
    assign_luno(s, '20', out_file)
    s.command('XTS', 'EXECUTE TASK AND SUSPEND SCI')
    s.fields([img, task, '0', '0', 'ME'])
    print(f'[XTS {tag}] launched...', flush=True)
    t0 = time.monotonic()
    deadline = t0 + timeout
    while time.monotonic() < deadline:
        txt = s.term.text()
        if ('SELECT ONE OF THE FOLLOWING' in txt or '[]' in txt) and 'EXECUTE TASK AND SUSPEND' not in txt:
            s.pump(0.5)
            break
        s.pump(0.3)
    dt = time.monotonic() - t0
    print(f'[XTS {tag}] finished in {dt:.1f}s:', [l.strip() for l in s.term.text().splitlines() if l.strip()][-3:], flush=True)
    release_luno(s, '20')

def run_pf(s, path, tag):
    s.command('PF', 'PRINT FILE')
    s.fields([path, 'NO', 'LP01', 'NO', '60', 'YES'])
    s.pump(0.6)
    txt = wait_bg(s, timeout=120)
    print(f'[PF {tag} ({path})]:', [l.strip() for l in txt.splitlines() if l.strip()][-2:], flush=True)

def main():
    # Reset print.out cleanly so it captures ONLY this PF evidence run!
    pout = WORK / 'print.out'
    if pout.exists():
        pout.unlink()

    extra = [
        '.DATA SYS300.LIFEK,REPLACE=YES',
        'FORMAT IMAGE,REPLACE',
        'PROCEDURE FTNRT',
        'INCLUDE SYS300.FTNRTO',
        'INCLUDE SYS300.FTNFPO',
        'TASK LIFE133',
        'INCLUDE SYS300.LIFEO',
        'END',
        '.EOD',
        '.DATA SYS300.MANDLK,REPLACE=YES',
        'FORMAT IMAGE,REPLACE',
        'PROCEDURE FTNRT',
        'INCLUDE SYS300.FTNRTO',
        'INCLUDE SYS300.FTNFPO',
        'TASK MANDEL',
        'INCLUDE SYS300.MNDLO',
        'END',
        '.EOD',
        'EBATCH',
    ]
    nrec = build_tap(WORK / 'stage6.tap', [
        ('SYS300.FTNRTO',  REPRO / 'ftnrt.obj'),
        ('SYS300.LIFE133', EXDIR / 'LIFE133.F99'),
        ('SYS300.MANDEL',  EXDIR / 'MANDEL.F99'),
    ], extra)
    print(f'Built stage6.tap ({nrec} records)', flush=True)

    s = DX10Session(WORK, EXE, ROM, port=24990, tape='stage6.tap')
    try:
        s.send(b'b d0\n', monitor=True, delay=0.4)
        s.wait_raw(lambda b: b'SYSTEM IPL' in b, seconds=20)
        s.send(b'\x1b[21~', delay=0.2); s.send(b'!', delay=0.6)
        s.command('IDT', 'INITIALIZE DATE AND TIME')
        s.fields(['1989', 'DEC', '30', '12', '0'])
        s.pump(0.5)
        print('IDT OK', flush=True)

        # 1. Import updated FTNRTO + LIFE133 + MANDEL + link control files
        s.command('XB', 'EXECUTE BATCH')
        s.fields(['MT01', 'SYS300.STG6LG'])
        s.pump(0.5)
        txt = wait_bg(s, timeout=90)
        print('[XB stage6]:', [l.strip() for l in txt.splitlines() if l.strip()], flush=True)

        # 2. Compile LIFE133 and MANDEL natively in DX10 via DXFTN
        run_dxftn(s, 'SYS300.LIFE133', 'SYS300.LIFEA', 'SYS300.LIFEL', 'SYS300.LIFECR', 'LIFE133')
        for l in ['21','22','23','24','25','26']: release_luno(s, l)
        run_dxftn(s, 'SYS300.MANDEL',  'SYS300.MNDLA', 'SYS300.MNDLL', 'SYS300.MNDLCR', 'MANDEL')
        for l in ['21','22','23','24','25','26']: release_luno(s, l)

        # 3. Assemble both natively via DX10 XMA
        run_xma(s, 'SYS300.LIFEA', 'SYS300.LIFEO', 'SYS300.LIFEM', 'LIFE133')
        run_xma(s, 'SYS300.MNDLA', 'SYS300.MNDLO', 'SYS300.MNDLM', 'MANDEL')

        # 4. Link both natively via DX10 XLE and map via MPF
        run_xle(s, 'SYS300.LIFEK',  'SYS300.LIFEP',  'SYS300.LIFEX',  'LIFE133')
        run_mpf(s, 'SYS300.LIFEP',  'SYS300.LIFEMP', 'LIFE133')
        run_xle(s, 'SYS300.MANDLK', 'SYS300.MANDLP', 'SYS300.MNDLX',  'MANDEL')
        run_mpf(s, 'SYS300.MANDLP', 'SYS300.MNDLMP', 'MANDEL')

        # 5. Execute LIFE133 and MANDEL natively via DX10 XTS!
        run_xts_134(s, 'SYS300.LIFEP',  'LIFE133', 'SYS300.LIFOUT', 'LIFE133', timeout=120)
        run_xts_134(s, 'SYS300.MANDLP', 'MANDEL',  'SYS300.MNDLOT', 'MANDEL',  timeout=300)

        # 6. PF (Print File) results, compiler listings, and memory maps to LP01!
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
            run_pf(s, path, tag)

        # Post-run SVS health check
        off = len(s.raw)
        s.command('SVS', 'SHOW VOLUME STATUS')
        s.fields(['SYS300', '', 'ST01', 'NO'])
        s.wait_raw(lambda b: b'VOLUME NAME: SYS300' in b, offset=off, seconds=15)
        print('[POST-STAGE6 SVS OK]: True', flush=True)
    finally:
        s.close()

    # Offline verification!
    d = Disk((WORK / 'working.dsk').read_bytes()); d.walk()
    for fn in ['SYS300.LIFECR', 'SYS300.MNDLCR']:
        print(f'=== {fn} ===')
        for r in readseq.records(d, fn):
            print(' ', r.decode('latin1','replace').rstrip())

    # Verify LIFE133 against expected-500x133.txt rows 1..133!
    life_recs = [r.decode('latin1','replace').ljust(133)[:133] for r in readseq.records(d, 'SYS300.LIFOUT')]
    # Strip trailing empty EOF record if present
    while life_recs and life_recs[-1] == ' '*133 and len(life_recs) > 133:
        life_recs.pop()
    ref_rows = REF_LIFE.read_text().splitlines()[:133]
    matches = sum(1 for a, b in zip(life_recs, ref_rows) if a == b)
    print(f'LIFE133 rows: {len(life_recs)}, exact 133-col char-for-char match vs expected-500x133.txt[:133]: {matches}/133')
    if matches < 133:
        for idx, (a, b) in enumerate(zip(life_recs, ref_rows), 1):
            if a != b:
                print(f'  MISMATCH row {idx}:\n    GOT: {a!r}\n    REF: {b!r}')
                break

    mnd_recs = [r.decode('latin1','replace').rstrip() for r in readseq.records(d, 'SYS300.MNDLOT')]
    while mnd_recs and mnd_recs[-1] == '' and len(mnd_recs) > 133:
        mnd_recs.pop()
    print(f'MANDEL rows: {len(mnd_recs)}, sample middle rows 55..78 (cols 1..100):')
    for r in mnd_recs[55:78]:
        print(' ', r[:100])

    print(f'LP01 print.out size: {pout.stat().st_size if pout.exists() else 0} bytes')

if __name__ == '__main__':
    main()
