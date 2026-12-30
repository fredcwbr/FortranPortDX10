#!/usr/bin/env python3
import fcntl, json, os, pty, re, select, socket, struct, subprocess, sys, termios, time
from pathlib import Path

TESTS_DIR = Path('/home/fredcw/co-scientist/FrtrnAdapt/co-scientist-outputs/Discuss - Build a full-sector DX10 installation-media experiment/CpuBoard/TMS99000/tests')
READSEQ_DIR = Path('/home/fredcw/co-scientist/FrtrnAdapt/.handover/session-tmp/dnos-fortran-20261230')
CAT_DIR = Path('/home/fredcw/co-scientist/FrtrnAdapt/co-scientist-outputs/TI-990 SYS300 software catalog recovery/sys300-catalog')
sys.path.insert(0, str(TESTS_DIR))
sys.path.insert(0, str(READSEQ_DIR))
sys.path.insert(0, str(CAT_DIR))
from run_media_boot import Terminal
import readseq

WORK = Path('/tmp/frtrnadapt-dx10-gate')
OBJ_DIR = Path('/tmp/frtrnadapt-dxbuild')
EXE = WORK / 'sim990'
ROM = Path('/home/fredcw/co-scientist/FrtrnAdapt/uploads/ti990-10.rom')

def build_tap(tap_path, files, extra_lines=()):
    def write_rec(f, line):
        b = line.encode('ascii')[:80].ljust(80, b' ')
        f.write(struct.pack('<I', len(b)) + b + struct.pack('<I', len(b)))
    count = 0
    with tap_path.open('wb') as f:
        for dxname, src in files:
            write_rec(f, f'.DATA {dxname},REPLACE=YES'); count += 1
            for line in Path(src).read_text().splitlines():
                write_rec(f, line); count += 1
            write_rec(f, '.EOD'); count += 1
        for line in extra_lines:
            write_rec(f, line); count += 1
        f.write(struct.pack('<I', 0))
        f.write(struct.pack('<I', 0))
    return count

class DX10Session:
    def __init__(self, work, exe, rom, port=24930, tape='NULL'):
        self.work = Path(work)
        self.term = Terminal()
        self.raw = bytearray()
        self.monitor = bytearray()
        self.vdt = None
        self.started = time.monotonic()
        self.trace = (self.work / 'stage1_trace.jsonl').open('w')
        cfg = ''.join(f'a v{i}/u >{0x100 + i * 0x20:X} 10 {port + i}\n' for i in range(4))
        cfg += (f'a t0 >F980 11 NULL\na m0 >F880 9 {tape}\n'
                'a p >180 14 print.out\n'
                'a d0 >F800 13 working.dsk\n')
        (self.work / 'session.cfg').write_text(cfg)
        self.master, slave = pty.openpty()
        def child_setup():
            os.setsid()
            fcntl.ioctl(0, termios.TIOCSCTTY, 0)
        self.process = subprocess.Popen(
            [str(exe), '-m', '10A', '-s', '512K', '-r', str(rom), '-c', 'session.cfg'],
            cwd=self.work, stdin=slave, stdout=slave, stderr=slave, preexec_fn=child_setup)
        os.close(slave)
        os.set_blocking(self.master, False)
        deadline = time.monotonic() + 8
        while self.vdt is None and time.monotonic() < deadline:
            self.pump(0.1)
            if self.process.poll() is not None:
                raise RuntimeError('Simulator exited early')
            try:
                self.vdt = socket.create_connection(('127.0.0.1', port), timeout=0.1)
                self.vdt.setblocking(False)
            except OSError:
                self.vdt = None
        if self.vdt is None:
            self.close()
            raise RuntimeError('VDT connect timeout')
        self.pump(0.2)

    def pump(self, seconds):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            readers = [self.master] + ([self.vdt] if self.vdt else [])
            ready, _, _ = select.select(readers, [], [], min(0.05, max(0, deadline - time.monotonic())))
            for r in ready:
                try:
                    data = os.read(r, 65536) if r == self.master else r.recv(65536)
                except (BlockingIOError, OSError):
                    continue
                if not data:
                    if r != self.master:
                        self.vdt.close(); self.vdt = None
                    continue
                if r == self.master:
                    self.monitor.extend(data)
                else:
                    self.raw.extend(data)
                    self.term.feed(data)
                    self.trace.write(json.dumps({'t': round(time.monotonic()-self.started, 3), 'rx': data.decode('latin1')}) + '\n')
                    self.trace.flush()

    def send(self, data, monitor=False, delay=0.15):
        if monitor:
            os.write(self.master, data)
        else:
            self.vdt.sendall(data)
        self.pump(delay)

    def text(self, s):
        for ch in s.encode('ascii'):
            self.send(bytes([ch]), delay=0.05)

    def enter(self, s):
        self.text(s)
        self.send(b'\r', delay=0.35)

    def wait_raw(self, pred, offset=0, seconds=60):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            if pred(bytes(self.raw[offset:])):
                self.pump(0.25)
                return bytes(self.raw[offset:])
            if self.process.poll() is not None:
                raise RuntimeError('Simulator exited')
            self.pump(0.1)
        raise RuntimeError('Timeout waiting; screen:\n' + self.term.text())

    def command(self, code, title):
        for _ in range(4):
            self.send(b'\x1b[20~', delay=0.35)
            self.enter(code)
            self.pump(0.4)
            head = '\n'.join(self.term.text().splitlines()[:5])
            if title in head:
                return
        raise RuntimeError(f'Expected {title!r}, got:\n' + self.term.text())

    def fields(self, values):
        for v in values:
            self.send(b'\x1b[23~', delay=0.12)
            self.text(v)
            self.send(b'\r', delay=0.35)

    def wait_bg(self, timeout=180):
        self.send(b'\x1b[20~', delay=0.35)
        self.enter('WAIT')
        self.pump(0.4)
        txt = self.term.text()
        if 'FOREGROUND COMMAND EXECUTING' not in txt and 'WAITING FOR BACKGROUND' not in txt:
            if 'WAIT' in txt:
                self.send(b'\x1b[23~', delay=0.12)
                self.send(b'\r', delay=0.4)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            txt = self.term.text()
            if 'FOREGROUND COMMAND EXECUTING' not in txt and 'WAITING FOR BACKGROUND' not in txt:
                self.pump(0.3)
                return self.term.text()
            self.pump(0.25)
        raise RuntimeError('Timeout in WAIT; screen:\n' + self.term.text())

    def close(self):
        if self.process.poll() is None:
            self.send(b'\x05', monitor=True, delay=0.2)
            self.send(b'q\n', monitor=True, delay=0.4)
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.terminate()
                self.process.wait(timeout=4)
        if self.vdt:
            try: self.vdt.close()
            except Exception: pass
        try: os.close(self.master)
        except Exception: pass
        self.trace.close()

def main():
    files = [
        ('SYS300.DXHOSTO', OBJ_DIR / 'dx10host.obj'),
        ('SYS300.DXENTO',  OBJ_DIR / 'dx10ent.obj'),
        ('SYS300.FORT1O',  OBJ_DIR / 'fortran1.obj'),
        ('SYS300.FORT2O',  OBJ_DIR / 'fortran2.obj'),
        ('SYS300.FORT3O',  OBJ_DIR / 'fortran3.obj'),
        ('SYS300.FORT4O',  OBJ_DIR / 'fortran4.obj'),
        ('SYS300.FTN7O',   OBJ_DIR / 'ftn7.obj'),
        ('SYS300.FTNRTO',  OBJ_DIR / 'ftnrt.obj'),
        ('SYS300.FTNFPO',  OBJ_DIR / 'ftnfp.obj'),
    ]
    extra = [
        '.DATA SYS300.DXFTNK,REPLACE=YES',
        'FORMAT IMAGE,REPLACE',
        'PROCEDURE FTNCOD',
        'INCLUDE SYS300.FORT1O',
        'INCLUDE SYS300.FORT2O',
        'INCLUDE SYS300.FORT3O',
        'INCLUDE SYS300.FORT4O',
        'INCLUDE SYS300.FTN7O',
        'INCLUDE SYS300.DXHOSTO',
        'TASK DXFTN',
        'INCLUDE SYS300.DXENTO',
        'END',
        '.EOD',
    ]
    nrec = build_tap(WORK / 'import.tap', files, extra)
    print(f'Built import.tap ({nrec} records)', flush=True)

    s = DX10Session(WORK, EXE, ROM, port=24930, tape='import.tap')
    try:
        s.send(b'b d0\n', monitor=True, delay=0.4)
        s.wait_raw(lambda b: b'SYSTEM IPL' in b, seconds=20)
        s.send(b'\x1b[21~', delay=0.2); s.send(b'!', delay=0.6)
        s.command('IDT', 'INITIALIZE DATE AND TIME')
        s.fields(['1989', 'DEC', '30', '12', '0'])
        s.pump(0.6)
        print('IDT OK', flush=True)

        # Run XB from MT01 -> SYS300.IMPOUT (runs in background!)
        s.command('XB', 'EXECUTE BATCH')
        s.fields(['MT01', 'SYS300.IMPOUT'])
        s.pump(0.6)
        print('XB submitted, waiting...', flush=True)
        txt = s.wait_bg(timeout=180)
        print('AFTER XB WAIT:\n' + '\n'.join(l for l in txt.splitlines() if l.strip()), flush=True)

        # Run XLE (runs in background!)
        s.command('XLE', 'EXECUTE LINKAGE EDITOR')
        s.fields(['SYS300.DXFTNK', 'SYS300.DXFTN', 'SYS300.DXFTNM', '80', '59'])
        s.pump(0.6)
        print('XLE submitted, waiting...', flush=True)
        txt = s.wait_bg(timeout=180)
        print('AFTER XLE WAIT:\n' + '\n'.join(l for l in txt.splitlines() if l.strip()), flush=True)

        # Run MPF
        s.command('MPF', 'MAP PROGRAM FILE')
        s.fields(['SYS300.DXFTN', 'SYS300.DXFTNP'])
        s.pump(1.5)
        print('AFTER MPF:\n' + '\n'.join(l for l in s.term.text().splitlines() if l.strip()), flush=True)
    finally:
        s.close()

    # Read output files offline via readseq
    from catalog import Disk
    d = Disk((WORK / 'working.dsk').read_bytes())
    d.walk()
    for fname in ['SYS300.IMPOUT', 'SYS300.DXFTNM', 'SYS300.DXFTNP']:
        print(f'================ {fname} ================')
        try:
            recs = readseq.records(d, fname)
            print(f'({len(recs)} records)')
            for r in recs[:120]:
                print(r.decode('latin1', 'replace').rstrip())
            if len(recs) > 120:
                print(f'... ({len(recs)-120} more records) ...')
                for r in recs[-40:]:
                    print(r.decode('latin1', 'replace').rstrip())
        except Exception as e:
            print(f'ERROR reading {fname}: {e}')

if __name__ == '__main__':
    main()
