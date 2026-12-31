#!/usr/bin/env python3
import hashlib, sys
from pathlib import Path

LP_DIR = Path('/home/fredcw/co-scientist/FrtrnAdapt/co-scientist-outputs/Discuss - Build a full-sector DX10 installation-media experiment/CpuBoard/TMS99000/software/ti990_os/sim990/lp01-native-eoj')
sys.path.insert(0, str(LP_DIR))
import catalog, patch, option_a
from install_lp01_eoj import locate_fdr_sector, write_logical_record

WORK = Path('/tmp/frtrnadapt-dx10-gate')
orig_raw = (WORK / 'working.dsk').read_bytes()
d = catalog.Disk(orig_raw); d.walk()

proga_fdr = d.fdrs['SYS300.S$PROGA']
proga_fdr_sec = locate_fdr_sector(d, 'SYS300.S$PROGA')
proga_data = d.file_records(proga_fdr)
oq_desc_off = catalog.u16(proga_data, 214) * 256 + 0x0D * 16
oq_desc = proga_data[oq_desc_off : oq_desc_off + 16]
oq_orig = proga_data[380*256 : 380*256 + 1502]

img_fdr = d.fdrs['SYS300.S$IMAGES']
img_fdr_sec = locate_fdr_sector(d, 'SYS300.S$IMAGES')
img_data = d.file_records(img_fdr)
d3_desc_off = catalog.u16(img_data, 222) * 256 + 0x23 * 16
d3_desc = img_data[d3_desc_off : d3_desc_off + 16]
d3_orig = img_data[1055*256 : 1055*256 + 1086]

fx = patch.load_fixtures()['modules']
assert oq_orig == bytes.fromhex(fx['OQCOPY']['hex']), 'OQCOPY payload mismatch!'
assert d3_orig == bytes.fromhex(fx['D300C']['hex']), 'D300C payload mismatch!'
print('OQCOPY & D300C payloads match fixtures.json 100% BIT-FOR-BIT!')
print('oq_desc:', oq_desc.hex(), 'd3_desc:', d3_desc.hex())

w_pkt = option_a.build_worker_option_a(base=0x0C1E, enable=1, luno=0xFFFE)
oq_new = patch.apply_in_memory(oq_orig, 0x0640, w_pkt) + bytes.fromhex(w_pkt['extension_hex'])
d3_pkt = option_a.build_d300c_option_a(base=0x633E, enable=1, cb=0x09F6)
d3_new = option_a.apply_d300c_option_a(d3_orig, d3_pkt)

buf = bytearray(orig_raw)
oq_padded = oq_new + b'\x00' * (7*256 - len(oq_new))
for i in range(7):
    write_logical_record(buf, d, proga_fdr, 4602 + i, oq_padded[i*256:(i+1)*256])
oq_desc_rec, oq_in = divmod(oq_desc_off, 256)
rec_buf = bytearray(proga_data[oq_desc_rec*256:(oq_desc_rec+1)*256])
rec_buf[oq_in:oq_in+16] = (
    len(oq_new).to_bytes(2, 'big')
    + bytes.fromhex('190011fa')
    + oq_desc[6:8]
    + bytes.fromhex('064000020204')
    + (0x0640 + len(oq_new)).to_bytes(2, 'big')
)
write_logical_record(buf, d, proga_fdr, oq_desc_rec, bytes(rec_buf))
r73p = bytearray(256); r73p[0:14] = bytes.fromhex('0003017c0006103e00011201edfe')
write_logical_record(buf, d, proga_fdr, 73, bytes(r73p))
pfdr_off = 16 + proga_fdr_sec * d.stride
buf[pfdr_off+36:pfdr_off+40] = (4609).to_bytes(4, 'big')

d3_padded = d3_new + b'\x00' * (6*256 - len(d3_new))
for i in range(6):
    write_logical_record(buf, d, img_fdr, 1077 + i, d3_padded[i*256:(i+1)*256])
d3_desc_rec, d3_in = divmod(d3_desc_off, 256)
irec_buf = bytearray(img_data[d3_desc_rec*256:(d3_desc_rec+1)*256])
irec_buf[d3_in:d3_in+16] = bytes.fromhex('052a01000435') + d3_desc[6:8] + bytes.fromhex('5f00220300000000')
write_logical_record(buf, d, img_fdr, d3_desc_rec, bytes(irec_buf))
r73i = bytearray(256); r73i[0:10] = bytes.fromhex('0002041f0005043bfbc4')
write_logical_record(buf, d, img_fdr, 73, bytes(r73i))
ifdr_off = 16 + img_fdr_sec * d.stride
buf[ifdr_off+36:ifdr_off+40] = (1083).to_bytes(4, 'big')

out = WORK / 'working_eoj.dsk'
out.write_bytes(buf)
print(f'Wrote {out} cleanly! sha256={hashlib.sha256(buf).hexdigest()}')
