#!/usr/bin/env python3
"""Build and exercise a99 only. Never launches a simulator or promotes media.

Frederico Carlos Wilhelms; original a99 Alan Beard/Ron Lepine.
Assistance: Academia Co-scientist / Academia.edu, GPT-6.1 Sol, remote Linux.
Outputs default to /tmp; this is not a native DX10 FORTRAN acceptance test.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT / 'a99' / 'Build'
SOURCES = ['a99main.c', 'a99pass1.c', 'a99pass2.c', 'a99psop.c']
PROBE = Path(__file__).resolve().parent / 'tests' / 'width_probe.c'
CASES = [
    ('eval', '1-3', 1, -2), ('eval', '1', 1, 1),
    ('eval', '-1', 1, -1), ('eval', '0', 1, 0),
    ('eval', '32768', 1, 32768), ('eval', '>FFFF', 1, 65535),
    ('eval', '>FFFF+1', 1, 65536), ('eval', "'AB'", 1, 0x4142),
    ('eval', '7*5', 1, 35), ('eval', '7/2', 1, 3),
    ('eval', '-7/2', 1, -3), ('eval', '>FF&>F', 1, 15),
    ('eval', '1|2', 1, 3), ('eval', '32768*32768', 1, 1073741824),
    ('eval', '32768*32768*2', 0, 0), ('eval', '>FFFF*>FFFF', 0, 0),
    ('eval', '1/0', 0, 0), ('eval', 'MISSING', 0, 0),
    ('eval', '32769', 0, 0), ('eval', '>10000', 0, 0),
    ('eval', '999999999999999999999999999999', 0, 0),
    ('decimal', '32768', 1, 32768), ('decimal', '32769', 0, 0),
    ('decimal', '1X', 0, 0), ('hex', '>FFFF', 1, 65535),
    ('hex', '>10000', 0, 0), ('hex', '>GG', 0, 0),
    ('lookup', 'LONG_SYMBOL_123456789', 1, -2),
    ('lookup', 'long_symbol_123456789', 1, -2),
]


def digest(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def run(argv, cwd, timeout=60):
    env = dict(os.environ, ASAN_OPTIONS='detect_leaks=0:abort_on_error=1',
               UBSAN_OPTIONS='halt_on_error=1:print_stacktrace=1')
    r = subprocess.run([str(a) for a in argv], cwd=cwd, env=env,
                       capture_output=True, text=True, timeout=timeout)
    return r.returncode, r.stdout, r.stderr


def aliases(out):
    # Explicit historical logical names; preserve original source bytes.
    pairs = {p.name: p for p in (ROOT / 'NCOMPILE').iterdir() if p.is_file()}
    pairs.update({'EQUATES:' + p.name: p for p in (ROOT / 'EQUATES').iterdir() if p.is_file()})
    pairs['FORTPAR:'] = ROOT / 'EQUATES' / 'MDOSFORT.EQ9'
    pairs['ii$s.a99'] = ROOT / 'INLIB' / 'II$S.A99'
    for name, p in pairs.items():
        for alias in {name, name.lower()}:
            link = out / alias
            if not link.exists(): link.symlink_to(p)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--out', type=Path)
    args = ap.parse_args()
    out = (args.out or Path(tempfile.mkdtemp(prefix='a99-width-check-'))).resolve()
    out.mkdir(parents=True, exist_ok=True)
    report = {'scope': 'host bootstrap only; native DX10 compiler gate NOT PASSED',
              'source_root': str(ROOT), 'variants': {}, 'checks': [], 'failures': []}

    def check(name, ok, detail=None):
        row = {'name': name, 'passed': bool(ok)}
        if detail is not None: row['detail'] = detail
        report['checks'].append(row)
        if not ok: report['failures'].append(name)

    variants = [('gcc-O0', 'gcc', ['-O0']), ('gcc-O2', 'gcc', ['-O2']),
                ('clang-O2', 'clang', ['-O2']),
                ('gcc-sanitized', 'gcc', ['-O1', '-g', '-fsanitize=address,undefined',
                 '-fno-sanitize-recover=all', '-fno-omit-frame-pointer', '-no-pie'])]
    reference = None
    for name, cc, optimization in variants:
        if not shutil.which(cc):
            check(name + '/tool-available', False)
            continue
        d = out / name
        d.mkdir(exist_ok=True)
        common = [cc, '-std=gnu89', '-fno-builtin', '-Wall', '-Wextra',
                  '-Wno-implicit-int', '-Wno-return-type',
                  '-Werror=incompatible-pointer-types', '-I', BUILD, *optimization]
        version = run([cc, '--version'], d)[1].splitlines()[0]
        rc, stdout, stderr = run(common + [BUILD / x for x in SOURCES] + ['-o', d/'a99'], d)
        (d/'build.log').write_text(stdout + stderr)
        check(name + '/build', rc == 0, {'exit': rc, 'legacy_warning_count': stderr.count('warning:')})
        if rc: continue
        rc, stdout, stderr = run(common + [PROBE] + [BUILD / x for x in SOURCES[1:]] + ['-o', d/'probe'], d)
        (d/'probe-build.log').write_text(stdout + stderr)
        check(name + '/probe-build', rc == 0)
        if rc: continue
        for mode, expr, kind, val in CASES:
            rc, stdout, stderr = run([d/'probe', mode, expr], d)
            try: result = json.loads(stdout.splitlines()[-1])
            except (ValueError, IndexError): result = {}
            ok = rc == 0 and result.get('kind') == kind and result.get('value') == val and result.get('canaries') == 1
            check(name + '/' + mode + '/' + expr, ok, result if ok else {'exit': rc, 'stdout': stdout, 'stderr': stderr})
        aliases(d)
        objects = {}
        for source in ['fortran1', 'fortran2', 'fortran3', 'fortran4', 'fortran6', 'fortran7', 'ii$s']:
            rc, stdout, stderr = run([d/'a99', '-o'+source, '-l'+source, '-pc', source], d)
            (d/(source+'.log')).write_text(stdout+stderr)
            m = re.search(r'Errors:\s*(\d+)', stdout)
            path = d/(source+'.x99')
            ok = rc == 0 and m is not None and int(m[1]) == 0 and path.exists() and not stderr
            check(name + '/module/' + source, ok, {'exit': rc, 'reported_errors': int(m[1]) if m else None,
                  'stderr': stderr})
            if ok: objects[source] = {'sha256': digest(path), 'bytes': path.stat().st_size}
        # Conditional branch and target byte order, not just expression return values.
        (d/'conditional.a99').write_text('        RORG 0\n        IFLT 1-3\n        DATA >1111\n        ELSE\n        DATA >2222\n        ENDIF\n        IFGE 1\n        DATA >3333\n        ELSE\n        DATA >4444\n        ENDIF\n        END\n')
        rc, stdout, stderr = run([d/'a99', '-oconditional', 'conditional'], d)
        obj = (d/'conditional.x99').read_text() if (d/'conditional.x99').exists() else ''
        check(name + '/conditional-and-no-listing', rc == 0 and 'B1111' in obj and 'B3333' in obj and
              'B2222' not in obj and 'B4444' not in obj and not stderr,
              {'exit': rc, 'stdout': stdout, 'stderr': stderr, 'object': obj})
        (d/'invalid.a99').write_text('        DATA MISSING\n        END\n')
        rc, stdout, stderr = run([d/'a99', '-linvalid', 'invalid'], d)
        check(name + '/error-exit', rc == 1 and bool(re.search(r'Errors:\s*[1-9]', stdout)) and not stderr,
              {'exit': rc, 'stdout': stdout, 'stderr': stderr})
        (d/'odd.a99').write_text('        BYTE >41\n        END\n')
        rc, stdout, stderr = run([d/'a99', '-oodd', '-lodd', 'odd'], d)
        check(name + '/odd-byte-finalize', rc == 0 and not stderr, {'exit': rc, 'stderr': stderr})
        report['variants'][name] = {'compiler': version, 'objects': objects}
        if reference is None: reference = objects
        else: check(name + '/object-byte-parity', objects == reference, {'equal_to': 'gcc-O0'})
    report['passed'] = not report['failures']
    report['check_count'] = len(report['checks'])
    (out/'result.json').write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps({'passed': report['passed'], 'checks': report['check_count'],
                      'failures': report['failures'], 'result': str(out/'result.json')}, indent=2))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
