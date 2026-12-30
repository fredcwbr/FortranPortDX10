#!/usr/bin/env python3
"""Reproducible host build of the DX10 FORTRAN compiler and runtime objects.

Builds the width-consistent host `a99` (with additive `-pa` XMA/SDSMAC mode),
assembles all 7 DX10 compiler modules and 2 DX10 runtime modules into TI SDSMAC
tagged object files using `asm990`, verifies zero assembly errors, zero
duplicate DEFs, and zero unresolved cross-module REFs, and emits a SHA-256
build manifest.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
COMP = REPO / 'compiler'
RT   = REPO / 'runtime'
NCOMP = REPO / 'upstream-sources/NCOMPILE'
EQU   = REPO / 'upstream-sources/EQUATES'

A99_SRCS = ['a99main.c', 'a99pass1.c', 'a99pass2.c', 'a99psop.c']

def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def run(cmd, cwd=None):
    res = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f'Command failed ({res.returncode}): {cmd}\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}')
    return res

def parse_sdsmac_obj(path: Path):
    """Parse a TI SDSMAC tagged object file sequentially by tag character."""
    defs, refs, segs = set(), set(), {}
    for raw in path.read_text(errors='replace').splitlines():
        line = raw[:72].rstrip()
        if not line or line.startswith(':'):
            break
        i = 0
        while i < len(line):
            tag = line[i]
            if tag == 'F':
                break
            elif tag == '0':
                segs['PSEG'] = int(line[i+1:i+5], 16)
                i += 13
            elif tag == 'M':
                segs[line[i+5:i+11].strip()] = int(line[i+1:i+5], 16)
                i += 15
            elif tag in ('A', 'B', 'C', 'D', 'S', 'T', '7', '8', '9', '1', '2'):
                i += 5
            elif tag in ('N', 'P'):
                i += 9
            elif tag in ('3', '4'):
                refs.add(line[i+5:i+11].strip())
                i += 11
            elif tag in ('5', '6'):
                defs.add(line[i+5:i+11].strip())
                i += 11
            elif tag in ('W', 'V', 'X', 'Y', 'Z'):
                if tag == 'W':
                    defs.add(line[i+5:i+11].strip())
                else:
                    refs.add(line[i+5:i+11].strip())
                i += 15
            else:
                i += 1
    return segs, defs, refs

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--out', type=Path, required=True, help='Output staging/build directory')
    ap.add_argument('--asm990', type=Path, required=True, help='Path to asm990 cross-assembler')
    ap.add_argument('--cc', default='gcc', help='Host C compiler for a99')
    args = ap.parse_args()

    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    asm990 = args.asm990.resolve()
    if not asm990.exists():
        sys.exit(f'asm990 not found: {asm990}')

    # 1. Build host a99
    a99 = out / 'a99'
    run([args.cc, '-std=gnu89', '-O2', '-o', str(a99), *[str(REPO / 'a99/Build' / s) for s in A99_SRCS]])

    # 2. Populate case-insensitive include symlinks in staging dir
    def link_both(name, target):
        for variant in (name.lower(), name.upper()):
            dst = out / variant
            if dst.is_symlink() or dst.exists():
                dst.unlink()
            dst.symlink_to(target)

    for f in EQU.iterdir():
        if f.is_file():
            link_both(f'EQUATES:{f.name}', f)
    for f in NCOMP.iterdir():
        if f.is_file():
            link_both(f.name, f)
    # Override with DX10-adapted files
    link_both('FORTPAR:', COMP / 'DX10FORT.EQ9')
    link_both('FORTRAN5.A99', COMP / 'FORTRAN5_DX10.A99')
    link_both('RADIX16_SCSN.A99', COMP / 'RADIX16_SCSN.A99')
    link_both('FORTRAN1_DX10.A99', COMP / 'FORTRAN1_DX10.A99')
    link_both('FORTRAN3_DX10.A99', COMP / 'FORTRAN3_DX10.A99')

    # 3. Assemble compiler modules via a99 -pa -> asm990
    a99_mods = [
        ('fortran1', 'fortran1_dx10'),
        ('fortran2', 'fortran2'),
        ('fortran3', 'fortran3_dx10'),
        ('fortran4', 'fortran4'),
    ]
    for mod, srcstem in a99_mods:
        run([str(a99), f'-o{mod}_xma', f'-l{mod}_a99', '-pa', srcstem], cwd=out)
        run([str(asm990), '-l', str(out / f'{mod}.lst'), '-o', str(out / f'{mod}.obj'), str(out / f'{mod}_xma.asm')])

    # 4. Assemble native XMA/SDSMAC modules directly via asm990
    direct_mods = [
        ('dx10host', COMP / 'DX10HOST.A99'),
        ('dx10ent',  COMP / 'DX10ENT.A99'),
        ('ftn7',     COMP / 'FTN7.A99'),
        ('ftnrt',    RT / 'FTNRT.A99'),
        ('ftnfp',    RT / 'FTNFP.A99'),
    ]
    for mod, src in direct_mods:
        run([str(asm990), '-l', str(out / f'{mod}.lst'), '-o', str(out / f'{mod}.obj'), str(src)])

    # 5. Verify zero assembly errors and check link-set symbol closure
    all_mods = [m for m, _ in a99_mods] + [m for m, _ in direct_mods]
    manifest = {'modules': {}, 'compiler_closure': {}, 'runtime_closure': {}}
    parsed = {}
    for mod in all_mods:
        lst = (out / f'{mod}.lst').read_text(errors='replace')
        if '0 Errors in assembly' not in lst:
            raise RuntimeError(f'Assembly errors in {mod}.lst')
        obj = out / f'{mod}.obj'
        segs, defs, refs = parse_sdsmac_obj(obj)
        parsed[mod] = (segs, defs, refs)
        manifest['modules'][mod] = {
            'obj_bytes': obj.stat().st_size,
            'obj_sha256': sha256(obj),
            'segments': {k: f'0x{v:04X}' for k, v in segs.items()},
            'defs': sorted(defs),
            'refs': sorted(refs),
        }

    # Check DXFTN compiler closure
    comp_mods = ['fortran1', 'fortran2', 'fortran3', 'fortran4', 'ftn7', 'dx10host', 'dx10ent']
    c_defs, c_dups, c_refs = set(), [], set()
    for m in comp_mods:
        _, d, r = parsed[m]
        for sym in d:
            if sym in c_defs:
                c_dups.append(sym)
            c_defs.add(sym)
        c_refs |= r
    c_unres = sorted(c_refs - c_defs)
    manifest['compiler_closure'] = {'duplicate_defs': c_dups, 'unresolved_refs': c_unres}
    if c_dups or c_unres:
        raise RuntimeError(f'Compiler closure failed: dups={c_dups}, unresolved={c_unres}')

    # Check FTNRT+FTNFP runtime closure
    rt_mods = ['ftnrt', 'ftnfp']
    r_defs, r_dups, r_refs = set(), [], set()
    for m in rt_mods:
        _, d, r = parsed[m]
        for sym in d:
            if sym in r_defs:
                r_dups.append(sym)
            r_defs.add(sym)
        r_refs |= r
    r_unres = sorted(r_refs - r_defs)
    manifest['runtime_closure'] = {'duplicate_defs': r_dups, 'unresolved_refs': r_unres}
    if r_dups or r_unres:
        raise RuntimeError(f'Runtime closure failed: dups={r_dups}, unresolved={r_unres}')

    (out / 'dx10_build_manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(f'DX10 build PASS: {len(all_mods)} modules, 0 errors, 0 duplicate DEFs, 0 unresolved REFs.')
    for mod in all_mods:
        info = manifest['modules'][mod]
        print(f"  {mod:10s} {info['obj_sha256'][:16]}  segs={info['segments']}")

if __name__ == '__main__':
    main()
