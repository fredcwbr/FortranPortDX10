#!/usr/bin/env python3
import sys, time
from pathlib import Path
sys.path.insert(0, '/tmp/frtrnadapt-dx10-gate')
from stage1_import_link import DX10Session, WORK, EXE, ROM
sys.path.insert(0, '/home/fredcw/co-scientist/FrtrnAdapt/.handover/session-tmp/dnos-fortran-20261230')
sys.path.insert(0, '/home/fredcw/co-scientist/FrtrnAdapt/co-scientist-outputs/TI-990 SYS300 software catalog recovery/sys300-catalog')
import readseq
from catalog import Disk

def send_data_file(s, path, lines):
    s.send(b'\x1b[20~', delay=0.35)
    s.enter(f'.DATA {path},REPLACE=YES')
    s.pump(0.4)
    for line in lines:
        s.enter(line)
        s.pump(0.1)
    s.enter('.EOD')
    s.pump(0.5)

def assign_luno(s, luno_hex, path):
    s.command('AL', 'ASSIGN LUNO')
    s.fields([f'>{luno_hex}', path, 'NO'])
    s.pump(0.4)

def run_dxftn(s, src, asm, lst, crt, tag):
    send_data_file(s, asm, [])
    send_data_file(s, lst, [])
    send_data_file(s, crt, [])
    send_data_file(s, 'SYS300.FTNSC1', [])
    send_data_file(s, 'SYS300.FTNSC2', [])
    assign_luno(s, '21', src)
    assign_luno(s, '22', asm)
    assign_luno(s, '23', lst)
    assign_luno(s, '24', 'SYS300.FTNSC1')
    assign_luno(s, '25', 'SYS300.FTNSC2')
    assign_luno(s, '26', crt)
    s.command('XTS', 'EXECUTE TASK AND SUSPEND SCI')
    s.fields(['SYS300.DXFTN', 'DXFTN', '0', '0', 'ME'])
    print(f'[{tag}] XTS DXFTN launched, waiting for return to SCI...', flush=True)
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        txt = s.term.text()
        if 'SELECT ONE OF THE FOLLOWING' in txt or '[]' in txt or 'ABNORMAL' in txt or 'ERROR' in txt:
            if 'EXECUTE TASK AND SUSPEND' not in txt:
                s.pump(0.5)
                break
        s.pump(0.3)
    print(f'[{tag}] AFTER XTS:', [l.strip() for l in s.term.text().splitlines() if l.strip()], flush=True)

def main():
    s = DX10Session(WORK, EXE, ROM, port=24944, tape='NULL')
    try:
        s.send(b'b d0\n', monitor=True, delay=0.4)
        s.wait_raw(lambda b: b'SYSTEM IPL' in b, seconds=20)
        s.send(b'\x1b[21~', delay=0.2); s.send(b'!', delay=0.6)
        s.command('IDT', 'INITIALIZE DATE AND TIME')
        s.fields(['1989', 'DEC', '30', '12', '0'])
        s.pump(0.5)
        print('IDT OK', flush=True)

        # Create FORTRAN source files natively inside DX10
        send_data_file(s, 'SYS300.HELLO', [
            '      PROGRAM HELLO',
            '      WRITE (*,100)',
            "  100 FORMAT ('HELLO FROM DX10 FORTRAN')",
            '      STOP',
            '      END',
        ])
        send_data_file(s, 'SYS300.CALLER', [
            '      PROGRAM CALLER',
            '      INTEGER I,J',
            '      I=7',
            '      J=-1',
            '      CALL PLUS(I,J)',
            '      WRITE (*,100) I,J',
            "  100 FORMAT ('CALL RESULT ',I6,1X,I6)",
            '      IF (I.NE.7.OR.J.NE.12) STOP 9',
            '      STOP',
            '      END',
        ])
        send_data_file(s, 'SYS300.PLUS', [
            '      SUBROUTINE PLUS(A,B)',
            '      INTEGER A,B',
            '      B=A+5',
            '      RETURN',
            '      END',
        ])
        print('Fixtures written natively in DX10', flush=True)

        run_dxftn(s, 'SYS300.HELLO',  'SYS300.HELLOA', 'SYS300.HELLOL', 'SYS300.HCRT', 'HELLO')
        run_dxftn(s, 'SYS300.CALLER', 'SYS300.CALLRA', 'SYS300.CALLRL', 'SYS300.CCRT', 'CALLER')
        run_dxftn(s, 'SYS300.PLUS',   'SYS300.PLUSA',  'SYS300.PLUSL',  'SYS300.PCRT', 'PLUS')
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
            for r in recs:
                print(r.decode('latin1', 'replace').rstrip())
        else:
            print('MISSING')

if __name__ == '__main__':
    main()
