#!/usr/bin/env python3
import sys, time
from pathlib import Path
sys.path.insert(0, '/tmp/frtrnadapt-dx10-gate')
from stage1_import_link import DX10Session, WORK, EXE, ROM
sys.path.insert(0, '/home/fredcw/co-scientist/FrtrnAdapt/.handover/session-tmp/dnos-fortran-20261230')
sys.path.insert(0, '/home/fredcw/co-scientist/FrtrnAdapt/co-scientist-outputs/TI-990 SYS300 software catalog recovery/sys300-catalog')
import readseq
from catalog import Disk

def wait_bg(s, timeout=180):
    s.send(b'\x1b[20~', delay=0.35)
    s.enter('WAIT')
    s.pump(0.4)
    txt = s.term.text()
    if 'FOREGROUND COMMAND EXECUTING' not in txt and 'TERMINATED' not in txt:
        if 'WAIT' in txt:
            s.send(b'\x1b[23~', delay=0.12)
            s.send(b'\r', delay=0.4)
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        txt = s.term.text()
        if 'FOREGROUND COMMAND EXECUTING' not in txt:
            s.pump(0.4)
            return s.term.text()
        s.pump(0.25)
    raise RuntimeError('Timeout in WAIT; screen:\n' + s.term.text())

def main():
    s = DX10Session(WORK, EXE, ROM, port=24940, tape='NULL')
    try:
        s.send(b'b d0\n', monitor=True, delay=0.4)
        s.wait_raw(lambda b: b'SYSTEM IPL' in b, seconds=20)
        s.send(b'\x1b[21~', delay=0.2); s.send(b'!', delay=0.6)
        s.command('IDT', 'INITIALIZE DATE AND TIME')
        s.fields(['1989', 'DEC', '30', '12', '0'])
        s.pump(0.5)
        print('IDT OK', flush=True)

        # Link SYS300.DXFTN using native DX10 XLE
        s.command('XLE', 'EXECUTE LINKAGE EDITOR')
        s.fields(['SYS300.DXFTNK', 'SYS300.DXFTN', 'SYS300.DXFTNM', '80', '59'])
        s.pump(0.6)
        print('XLE submitted...', flush=True)
        txt = wait_bg(s, timeout=180)
        print('AFTER XLE WAIT:', [l.strip() for l in txt.splitlines() if l.strip()], flush=True)

        # Map SYS300.DXFTN with native DX10 MPF
        s.command('MPF', 'MAP PROGRAM FILE')
        s.fields(['SYS300.DXFTN', 'SYS300.DXFTNP'])
        s.pump(1.5)
        print('AFTER MPF:', [l.strip() for l in s.term.text().splitlines() if l.strip()], flush=True)
    finally:
        s.close()

    d = Disk((WORK / 'working.dsk').read_bytes()); d.walk()
    for fn in ['SYS300.DXFTNM', 'SYS300.DXFTNP']:
        print(f'================ {fn} ================')
        if fn in d.fdrs:
            recs = readseq.records(d, fn)
            print(f'({len(recs)} records)')
            for r in recs:
                print(r.decode('latin1', 'replace').rstrip())
        else:
            print('MISSING!')

if __name__ == '__main__':
    main()
