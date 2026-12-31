#!/usr/bin/env python3
import fcntl, json, os, pty, select, shutil, signal, socket, subprocess, sys, termios, time
from pathlib import Path

TESTS_DIR = Path('/home/fredcw/co-scientist/FrtrnAdapt/co-scientist-outputs/Discuss - Build a full-sector DX10 installation-media experiment/CpuBoard/TMS99000/tests')
sys.path.insert(0, str(TESTS_DIR))
from run_media_boot import Terminal

WORK = Path('/tmp/frtrnadapt-dx10-gate')
EXE = WORK / 'sim990'
ROM = Path('/home/fredcw/co-scientist/FrtrnAdapt/uploads/ti990-10.rom')
LPRIP = Path('/tmp/frtrnadapt-lprip-build/lprip')
FILTER = Path('/tmp/frtrnadapt-lprip-build/sim990_1403_filter')
PRT1403 = Path('/home/fredcw/co-scientist/FrtrnAdapt/co-scientist-outputs/LP spooler ripper design for SIM990/prt1403/prt1403')
PYDEPS = '/tmp/frtrnadapt-prt1403-py'

UNSYNCED_BASE = Path('/mnt/unsynced/frtrnadapt-eoj-' + time.strftime('%Y%m%d-%H%M%S'))
LP_FILE = UNSYNCED_BASE / 'lp01.out'
LPRIP_ROOT = UNSYNCED_BASE / 'lprip'
PDF_OUT = WORK / 'pdfs-1403'

JOBS = [
    ('SYS300.LIFEL',  '01-LIFE133-compiler-listing'),
    ('SYS300.LIFEM',  '02-LIFE133-xma-listing'),
    ('SYS300.LIFEX',  '03-LIFE133-xle-map'),
    ('SYS300.LIFEMP', '04-LIFE133-mpf-map'),
    ('SYS300.LIFOUT', '05-LIFE133-133x133-output'),
    ('SYS300.MNDLL',  '06-MANDEL-compiler-listing'),
    ('SYS300.MNDLM',  '07-MANDEL-xma-listing'),
    ('SYS300.MNDLX',  '08-MANDEL-xle-map'),
    ('SYS300.MNDLMP', '09-MANDEL-mpf-map'),
    ('SYS300.MNDLOT', '10-MANDEL-133x133-output'),
]

class SimSession:
    def __init__(self, port=25010):
        self.term = Terminal()
        self.raw = bytearray()
        self.monitor = bytearray()
        self.vdt = None
        cfg = ''.join(f'a v{i}/u >{0x100 + i * 0x20:X} 10 {port + i}\n' for i in range(4))
        cfg += (f'a t0 >F980 11 NULL\na m0 >F880 9 NULL\n'
                f'a p >180 14 {LP_FILE}\n'
                'a d0 >F800 13 working_eoj.dsk\n')
        (WORK / 'session_eoj.cfg').write_text(cfg)
        self.master, slave = pty.openpty()
        def child_setup():
            os.setsid()
            fcntl.ioctl(0, termios.TIOCSCTTY, 0)
        self.process = subprocess.Popen(
            [str(EXE), '-m', '10A', '-s', '512K', '-r', str(ROM), '-c', 'session_eoj.cfg'],
            cwd=WORK, stdin=slave, stdout=slave, stderr=slave, preexec_fn=child_setup)
        os.close(slave)
        os.set_blocking(self.master, False)
        deadline = time.monotonic() + 8
        while self.vdt is None and time.monotonic() < deadline:
            self.pump(0.1)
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

    def send(self, data, monitor=False, delay=0.15):
        if monitor: os.write(self.master, data)
        else: self.vdt.sendall(data)
        self.pump(delay)

    def text(self, s):
        for ch in s.encode('ascii'):
            self.send(bytes([ch]), delay=0.04)

    def enter(self, s):
        self.text(s)
        self.send(b'\r', delay=0.35)

    def wait_raw(self, pred, offset=0, seconds=30):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            if pred(bytes(self.raw[offset:])):
                self.pump(0.25)
                return bytes(self.raw[offset:])
            self.pump(0.1)
        raise RuntimeError('Timeout waiting:\n' + self.term.text())

    def command(self, code, title):
        for _ in range(4):
            self.send(b'\x1b[20~', delay=0.35)
            self.enter(code)
            self.pump(0.4)
            if title in '\n'.join(self.term.text().splitlines()[:5]):
                return
        raise RuntimeError(f'Expected {title!r}, got:\n' + self.term.text())

    def fields(self, values):
        for v in values:
            self.send(b'\x1b[23~', delay=0.12)
            self.text(v)
            self.send(b'\r', delay=0.35)

    def close(self):
        if self.process.poll() is None:
            self.send(b'\x05', monitor=True, delay=0.2)
            self.send(b'q\n', monitor=True, delay=0.4)
            try: self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.terminate(); self.process.wait(timeout=4)
        if self.vdt:
            try: self.vdt.close()
            except Exception: pass
        try: os.close(self.master)
        except Exception: pass

def lprip_status():
    r = subprocess.run([str(LPRIP), 'status', '--root', str(LPRIP_ROOT), '--printer', 'LP01'],
                       capture_output=True, text=True, timeout=10)
    return r.returncode, r.stdout, r.stderr

def main():
    UNSYNCED_BASE.mkdir(parents=True, mode=0o755)
    LPRIP_ROOT.mkdir(mode=0o700)
    if PDF_OUT.exists():
        shutil.rmtree(PDF_OUT)
    PDF_OUT.mkdir(parents=True)

    # 1. Start sim990 first so it opens/creates LP_FILE (exact inode)
    s = SimSession(port=25010)
    lprip_proc = None
    try:
        s.send(b'b d0\n', monitor=True, delay=0.4)
        s.wait_raw(lambda b: b'SYSTEM IPL' in b, seconds=20)
        assert LP_FILE.exists(), f'LP_FILE not created by sim990: {LP_FILE}'
        print(f'sim990 booted on working_eoj.dsk; LP01 attached to {LP_FILE}', flush=True)

        # 2. Start lprip serve in framed-eoj mode on the live LP_FILE
        lprip_proc = subprocess.Popen(
            [str(LPRIP), 'serve', '--root', str(LPRIP_ROOT), '--printers', 'LP01',
             '--native-source', str(LP_FILE), '--native-from', 'beginning',
             '--native-mode', 'framed-eoj'],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
        )
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            rc, out, _ = lprip_status()
            if rc == 0:
                print('lprip serve READY (framed-eoj):', json.loads(out).get('wire_protocol'), flush=True)
                break
            time.sleep(0.1)
        else:
            raise RuntimeError('lprip failed to start: ' + (lprip_proc.stderr.read() if lprip_proc.poll() is not None else 'running'))

        # 3. IDT in DX10
        s.send(b'\x1b[21~', delay=0.2); s.send(b'!', delay=0.6)
        s.command('IDT', 'INITIALIZE DATE AND TIME')
        s.fields(['1989', 'DEC', '30', '12', '0'])
        s.pump(0.5)
        print('IDT OK', flush=True)

        # 4. Submit each PF job and wait for lprip automatic framed-eoj cut (.READY)!
        for idx, (dxpath, label) in enumerate(JOBS, 1):
            s.command('PF', 'PRINT FILE')
            # Use 999 lines/page for 133x133 graphic outputs so no spurious 60-line page breaks split the picture;
            # standard 60 lines/page for compiler/assembler/linker listings!
            lpp = '999' if dxpath in ('SYS300.LIFOUT', 'SYS300.MNDLOT') else '60'
            s.fields([dxpath, 'NO', 'LP01', 'NO', lpp, 'YES'])
            t0 = time.monotonic()
            while time.monotonic() - t0 < 90:
                s.pump(0.25)
                ready = sorted(LPRIP_ROOT.rglob('*.READY'))
                if len(ready) >= idx:
                    break
            else:
                _, st_out, _ = lprip_status()
                raise RuntimeError(f'Timeout waiting for lprip EOJ cut #{idx} ({dxpath}); lp01 size={LP_FILE.stat().st_size}, status={st_out}')
            rfile = sorted(LPRIP_ROOT.rglob('*.READY'))[idx - 1]
            stem = rfile.with_suffix('')
            mf = json.loads(Path(str(stem) + '.json').read_text())
            print(f'[{idx:02d}/10] {label} ({dxpath}): EOJ SEALED! proto={mf["wire_protocol"]} wire={mf["wire_bytes"]}B body={Path(str(stem)+".body").stat().st_size}B', flush=True)

        # Check final lprip status
        _, st_out, _ = lprip_status()
        st = json.loads(st_out)
        print('FINAL lprip status:', json.dumps({
            'wire_protocol': st['wire_protocol'],
            'reports_this_session': st['reports_this_session'],
            'unresolved_wire_bytes': st['unresolved_wire_bytes'],
            'state': st.get('state'),
        }), flush=True)

        # Post-run SVS health check
        off = len(s.raw)
        s.command('SVS', 'SHOW VOLUME STATUS')
        s.fields(['SYS300', '', 'ST01', 'NO'])
        s.wait_raw(lambda b: b'VOLUME NAME: SYS300' in b, offset=off, seconds=15)
        print('[POST-EOJ-PF SVS OK]: True', flush=True)
    finally:
        s.close()
        if lprip_proc is not None and lprip_proc.poll() is None:
            lprip_proc.send_signal(signal.SIGTERM)
            lprip_proc.wait(timeout=8)

    # 5. Render all 10 sealed .wire reports via sim990_1403_filter + prt1403 -> IBM 1403 greenbar PDFs!
    ready_files = sorted(LPRIP_ROOT.rglob('*.READY'))
    assert len(ready_files) == len(JOBS), f'Expected {len(JOBS)} reports, got {len(ready_files)}'
    env = os.environ.copy()
    env['PYTHONPATH'] = PYDEPS
    summary = {
        'lp01_unsynced_path': str(LP_FILE),
        'lp01_wire_bytes': LP_FILE.stat().st_size,
        'lprip_root': str(LPRIP_ROOT),
        'reports': [],
    }
    for (dxpath, label), rfile in zip(JOBS, ready_files):
        stem = rfile.with_suffix('')
        wire_path = Path(str(stem) + '.wire')
        mf_path = Path(str(stem) + '.json')
        txt_path = PDF_OUT / f'{label}.1403.txt'
        pdf_path = PDF_OUT / f'{label}.pdf'
        shutil.copy2(mf_path, PDF_OUT / f'{label}.manifest.json')
        with wire_path.open('rb') as fin, txt_path.open('wb') as fout:
            subprocess.check_call([str(FILTER)], stdin=fin, stdout=fout)
        subprocess.check_call(
            ['python3', str(PRT1403), '-e', '--report-trailers', '-i', label,
             '-o', str(pdf_path), str(txt_path)],
            env=env
        )
        assert pdf_path.exists() and pdf_path.stat().st_size > 0
        mf = json.loads(mf_path.read_text())
        print(f'  PDF READY: {pdf_path.name} ({pdf_path.stat().st_size} bytes, proto={mf["wire_protocol"]})', flush=True)
        summary['reports'].append({
            'dx10_file': dxpath,
            'label': label,
            'wire_protocol': mf['wire_protocol'],
            'host_state': mf['host_state'],
            'wire_bytes': mf['wire_bytes'],
            'pdf_file': pdf_path.name,
            'pdf_bytes': pdf_path.stat().st_size,
        })
    (PDF_OUT / 'lprip-1403-summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    shutil.copy2(LP_FILE, PDF_OUT / 'lp01-framed-eoj-raw.bin')
    print(f'ALL 10 IBM 1403 PDFs GENERATED IN {PDF_OUT}!', flush=True)

if __name__ == '__main__':
    main()
