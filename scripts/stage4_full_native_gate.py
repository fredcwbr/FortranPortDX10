#!/usr/bin/env python3
import sys, time
from pathlib import Path
sys.path.insert(0, '/tmp/frtrnadapt-dx10-gate')
from stage1_import_link import DX10Session, build_tap, WORK, EXE, ROM, OBJ_DIR
from stage2_link_dxftn import wait_bg
from stage3_compile_gate import send_data_file, assign_luno, run_dxftn
from stage3b_relink_and_compile import release_luno
sys.path.insert(0, '/home/fredcw/co-scientist/FrtrnAdapt/.handover/session-tmp/dnos-fortran-20261230')
sys.path.insert(0, '/home/fredcw/co-scientist/FrtrnAdapt/co-scientist-outputs/TI-990 SYS300 software catalog recovery/sys300-catalog')
import readseq
from catalog import Disk

def run_xma(s, src, obj, lst, tag):
    s.command('XMA', 'EXECUTE MACRO ASSEMBLER')
    s.fields([src, obj, lst, 'ST01', '', '', '80', '60'])
    s.pump(0.5)
    txt = wait_bg(s, timeout=120)
    print(f'[XMA {tag}]:', [l.strip() for l in txt.splitlines() if l.strip()], flush=True)

def run_xle(s, ctl, img, lmap, tag):
    s.command('XLE', 'EXECUTE LINKAGE EDITOR')
    s.fields([ctl, img, lmap, '80', '59'])
    s.pump(0.5)
    txt = wait_bg(s, timeout=120)
    print(f'[XLE {tag}]:', [l.strip() for l in txt.splitlines() if l.strip()], flush=True)

def run_mpf(s, img, mpf_out, tag):
    s.command('MPF', 'MAP PROGRAM FILE')
    s.fields([img, mpf_out])
    s.pump(1.2)
    print(f'[MPF {tag}] done', flush=True)

def run_prog_xts(s, img, task, out_file, tag):
    send_data_file(s, out_file, [])
    assign_luno(s, '20', out_file)
    s.command('XTS', 'EXECUTE TASK AND SUSPEND SCI')
    s.fields([img, task, '0', '0', 'ME'])
    print(f'[XTS {tag}] launched...', flush=True)
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        txt = s.term.text()
        if ('SELECT ONE OF THE FOLLOWING' in txt or '[]' in txt) and 'EXECUTE TASK AND SUSPEND' not in txt:
            s.pump(0.5)
            break
        s.pump(0.25)
    print(f'[XTS {tag}] returned:', [l.strip() for l in s.term.text().splitlines() if l.strip()][-3:], flush=True)
    release_luno(s, '20')

def main():
    # Update FORT3O and FTNRTO on working.dsk via XB MT01
    nrec = build_tap(WORK / 'update2.tap', [
        ('SYS300.FORT3O', OBJ_DIR / 'fortran3.obj'),
        ('SYS300.FTNRTO', OBJ_DIR / 'ftnrt.obj'),
    ], ['EBATCH'])
    print(f'Built update2.tap ({nrec} records)', flush=True)

    s = DX10Session(WORK, EXE, ROM, port=24970, tape='update2.tap')
    try:
        s.send(b'b d0\n', monitor=True, delay=0.4)
        s.wait_raw(lambda b: b'SYSTEM IPL' in b, seconds=20)
        s.send(b'\x1b[21~', delay=0.2); s.send(b'!', delay=0.6)
        s.command('IDT', 'INITIALIZE DATE AND TIME')
        s.fields(['1989', 'DEC', '30', '12', '0'])
        s.pump(0.5)
        print('IDT OK', flush=True)

        # 1. Import updated FORT3O & FTNRTO and relink DXFTN
        s.command('XB', 'EXECUTE BATCH')
        s.fields(['MT01', 'SYS300.UPD2LG'])
        s.pump(0.5)
        txt = wait_bg(s, timeout=90)
        print('[XB update2]:', [l.strip() for l in txt.splitlines() if l.strip()], flush=True)

        run_xle(s, 'SYS300.DXFTNK', 'SYS300.DXFTN', 'SYS300.DXFTNM', 'DXFTN')

        # 2. Compile HELLO, CALLER, PLUS natively inside DX10 using DXFTN
        run_dxftn(s, 'SYS300.HELLO',  'SYS300.HELLOA', 'SYS300.HELLOL', 'SYS300.HCRT', 'HELLO')
        for l in ['21','22','23','24','25','26']: release_luno(s, l)
        run_dxftn(s, 'SYS300.CALLER', 'SYS300.CALLRA', 'SYS300.CALLRL', 'SYS300.CCRT', 'CALLER')
        for l in ['21','22','23','24','25','26']: release_luno(s, l)
        run_dxftn(s, 'SYS300.PLUS',   'SYS300.PLUSA',  'SYS300.PLUSL',  'SYS300.PCRT', 'PLUS')
        for l in ['21','22','23','24','25','26']: release_luno(s, l)

        # 3. Assemble emitted XMA sources independently using native DX10 XMA
        run_xma(s, 'SYS300.HELLOA', 'SYS300.HELLOO', 'SYS300.HELLOM', 'HELLO')
        run_xma(s, 'SYS300.CALLRA', 'SYS300.CALLRO', 'SYS300.CALLRM', 'CALLER')
        run_xma(s, 'SYS300.PLUSA',  'SYS300.PLUSO',  'SYS300.PLUSM',  'PLUS')

        # 4. Create XLE control files natively inside DX10
        send_data_file(s, 'SYS300.HELLOK', [
            'FORMAT IMAGE,REPLACE',
            'PROCEDURE FTNRT',
            'INCLUDE SYS300.FTNRTO',
            'INCLUDE SYS300.FTNFPO',
            'TASK HELLO',
            'INCLUDE SYS300.HELLOO',
            'END',
        ])
        send_data_file(s, 'SYS300.CALLK', [
            'FORMAT IMAGE,REPLACE',
            'PROCEDURE FTNRT',
            'INCLUDE SYS300.FTNRTO',
            'INCLUDE SYS300.FTNFPO',
            'PROCEDURE PLUS',
            'INCLUDE SYS300.PLUSO',
            'TASK CALLER',
            'INCLUDE SYS300.CALLRO',
            'END',
        ])

        # 5. Link HELLO and CALLER+PLUS natively via DX10 XLE and map with MPF
        run_xle(s, 'SYS300.HELLOK', 'SYS300.HELLOP', 'SYS300.HELLOX', 'HELLO')
        run_mpf(s, 'SYS300.HELLOP', 'SYS300.HELLMP', 'HELLO')
        run_xle(s, 'SYS300.CALLK',  'SYS300.CALLP',  'SYS300.CALLX',  'CALLER+PLUS')
        run_mpf(s, 'SYS300.CALLP',  'SYS300.CALLMP', 'CALLER+PLUS')

        # 6. Execute HELLO and CALLER+PLUS natively via DX10 XTS!
        run_prog_xts(s, 'SYS300.HELLOP', 'HELLO',  'SYS300.HOUT', 'HELLO')
        run_prog_xts(s, 'SYS300.CALLP',  'CALLER', 'SYS300.COUT', 'CALLER+PLUS')

        # 7. Verify SCI still responsive after both runs (SVS)
        s.command('SVS', 'SHOW VOLUME STATUS')
        s.fields(['SYS300', '', 'ST01', 'NO'])
        s.pump(1.0)
        print('[POST-GATE SVS OK]:', 'VOLUME NAME: SYS300' in s.term.text(), flush=True)
    finally:
        s.close()

    # Dump key outputs offline!
    d = Disk((WORK / 'working.dsk').read_bytes()); d.walk()
    for fn in ['SYS300.PLUSA', 'SYS300.HELLOM', 'SYS300.CALLRM', 'SYS300.PLUSM',
               'SYS300.HELLOX', 'SYS300.HELLMP', 'SYS300.CALLX', 'SYS300.CALLMP',
               'SYS300.HOUT', 'SYS300.COUT']:
        print(f'================ {fn} ================')
        if fn in d.fdrs:
            recs = readseq.records(d, fn)
            print(f'({len(recs)} records)')
            if fn.endswith('M') and len(recs) > 40:
                for r in recs[-30:]:
                    print(r.decode('latin1', 'replace').rstrip())
            else:
                for r in recs:
                    print(r.decode('latin1', 'replace').rstrip())
        else:
            print('MISSING')

if __name__ == '__main__':
    main()
