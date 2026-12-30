#!/usr/bin/env python3
import sys, time
from pathlib import Path
sys.path.insert(0, '/tmp/frtrnadapt-dx10-gate')
from stage1_import_link import DX10Session, WORK, EXE, ROM
from stage2_link_dxftn import wait_bg
from stage3_compile_gate import send_data_file, assign_luno, run_dxftn
from stage3b_relink_and_compile import release_luno
from stage4_full_native_gate import run_xma, run_xle, run_mpf, run_prog_xts
sys.path.insert(0, '/home/fredcw/co-scientist/FrtrnAdapt/.handover/session-tmp/dnos-fortran-20261230')
sys.path.insert(0, '/home/fredcw/co-scientist/FrtrnAdapt/co-scientist-outputs/TI-990 SYS300 software catalog recovery/sys300-catalog')
import readseq
from catalog import Disk

def main():
    s = DX10Session(WORK, EXE, ROM, port=24974, tape='NULL')
    try:
        s.send(b'b d0\n', monitor=True, delay=0.4)
        s.wait_raw(lambda b: b'SYSTEM IPL' in b, seconds=20)
        s.send(b'\x1b[21~', delay=0.2); s.send(b'!', delay=0.6)
        s.command('IDT', 'INITIALIZE DATE AND TIME')
        s.fields(['1989', 'DEC', '30', '12', '0'])
        s.pump(0.5)
        print('IDT OK', flush=True)

        # Create TI Radix-16 + REAL FUNCTION fixtures natively in DX10
        send_data_file(s, 'SYS300.RADD', [
            '      REAL FUNCTION RADD(X,Y)',
            '      REAL X,Y',
            '      RADD=X+Y',
            '      RETURN',
            '      END',
        ])
        send_data_file(s, 'SYS300.R16DRV', [
            '      PROGRAM R16DRV',
            '      REAL A,B,C,D,E,S,RADD',
            '      A=-1.0',
            '      B=0.5',
            '      C=-0.03125',
            '      D=100.0',
            '      E=(D*B)+A',
            '      S=RADD(E,3.5)',
            '      WRITE (*,100) A,B,C,D',
            '      WRITE (*,110) E,S',
            "  100 FORMAT ('R16 CONST ',4E12.4)",
            "  110 FORMAT ('R16 CALC  ',2E12.4)",
            '      IF (S.LT.52.4.OR.S.GT.52.6) STOP 9',
            '      STOP',
            '      END',
        ])
        print('R16 fixtures written', flush=True)

        # Compile natively with DXFTN
        run_dxftn(s, 'SYS300.RADD',   'SYS300.RADDA',  'SYS300.RADDL',  'SYS300.RDCRT',  'RADD')
        for l in ['21','22','23','24','25','26']: release_luno(s, l)
        run_dxftn(s, 'SYS300.R16DRV', 'SYS300.R16A',   'SYS300.R16L',   'SYS300.R16CRT', 'R16DRV')
        for l in ['21','22','23','24','25','26']: release_luno(s, l)

        # Assemble natively with XMA
        run_xma(s, 'SYS300.RADDA', 'SYS300.RADDO', 'SYS300.RADDM', 'RADD')
        run_xma(s, 'SYS300.R16A',  'SYS300.R16O',  'SYS300.R16M',  'R16DRV')

        # Link natively with XLE (RADD as separate PROCEDURE!)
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

        # Run natively via XTS!
        run_prog_xts(s, 'SYS300.R16P', 'R16DRV', 'SYS300.R16OUT', 'R16DRV+RADD')

        # Post-run SCI health check: SVS
        off = len(s.raw)
        s.command('SVS', 'SHOW VOLUME STATUS')
        s.fields(['SYS300', '', 'ST01', 'NO'])
        s.wait_raw(lambda b: b'VOLUME NAME: SYS300' in b, offset=off, seconds=15)
        print('[POST-GATE SVS OK]: True', flush=True)
    finally:
        s.close()

    d = Disk((WORK / 'working.dsk').read_bytes()); d.walk()
    for fn in ['SYS300.RDCRT', 'SYS300.RADDA', 'SYS300.R16CRT', 'SYS300.R16A',
               'SYS300.R16X', 'SYS300.R16MP', 'SYS300.R16OUT']:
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
