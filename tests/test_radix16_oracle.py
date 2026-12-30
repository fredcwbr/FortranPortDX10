#!/usr/bin/env python3
"""Verify the TI-990 Radix-16 decimal conversion algorithm in RADIX16_SCSN.A99
against exact bit encodings measured from DNOS FORT-78 1.3.0 (USERS.NUM2O).
"""
import unittest

def scsn_r16(text: str, double: bool = False):
    """Bit-exact model of RADIX16_SCSN.A99 (64-bit binary mantissa + 80-bit DIV 10)."""
    s = text.strip().upper().replace('D', 'E')
    neg = False
    if s.startswith('-'):
        neg = True; s = s[1:]
    elif s.startswith('+'):
        s = s[1:]
    exp10 = 0
    if 'E' in s:
        s, epart = s.split('E', 1)
        exp10 = int(epart)
    if '.' in s:
        ipart, fpart = s.split('.', 1)
        exp10 -= len(fpart)
        digits = ipart + fpart
    else:
        digits = s
    digits = digits.lstrip('0')
    if not digits:
        return (0, 0, 0, 0) if double else (0, 0)

    # Accumulate 64-bit unsigned integer mantissa (exact mirror of RADIX16_SCSN)
    m = 0
    for ch in digits:
        d = ord(ch) - ord('0')
        if m <= (0xFFFFFFFFFFFFFFFF - d) // 10:
            m = m * 10 + d
        else:
            exp10 += 1

    bin_exp = 64
    def norm_hi():
        nonlocal m, bin_exp
        while m and (m & (1 << 63)) == 0:
            m <<= 1
            bin_exp -= 1

    norm_hi()
    while exp10 > 0:
        # Make room for *10 without overflow (top 4 bits must be 0)
        while m >= (1 << 60):
            m >>= 1
            bin_exp += 1
        m *= 10
        exp10 -= 1
        norm_hi()

    while exp10 < 0:
        # 80-bit divide by 10 to preserve guard bits
        norm_hi()
        q = (m << 16) // 10
        # Normalize 80-bit quotient into 64 bits
        shift = 0
        while q >= (1 << 64):
            q >>= 1
            shift += 1
        m = q
        bin_exp = bin_exp - 16 + shift
        exp10 += 1
        norm_hi()

    # Convert binary exponent to radix-16 excess-64 exponent
    rem = bin_exp % 4
    if rem != 0:
        rshift = 4 - rem
        m >>= rshift
        bin_exp += rshift
    hex_exp = (bin_exp // 4) + 0x40
    if hex_exp <= 0:
        return (0, 0, 0, 0) if double else (0, 0)
    if hex_exp >= 0x80:
        raise OverflowError('TI radix-16 overflow')

    # Round to nearest (24-bit fraction for REAL*4, 56-bit fraction for REAL*8)
    if not double:
        frac = m >> 40
        if (m >> 39) & 1:
            frac += 1
            if frac >= (1 << 24):
                frac >>= 4
                hex_exp += 1
        w0 = ((0x80 if neg else 0) | hex_exp) << 8 | ((frac >> 16) & 0xFF)
        w1 = frac & 0xFFFF
        return (w0, w1)
    else:
        frac = m >> 8
        if (m >> 7) & 1:
            frac += 1
            if frac >= (1 << 56):
                frac >>= 4
                hex_exp += 1
        w0 = ((0x80 if neg else 0) | hex_exp) << 8 | ((frac >> 48) & 0xFF)
        w1 = (frac >> 32) & 0xFFFF
        w2 = (frac >> 16) & 0xFFFF
        w3 = frac & 0xFFFF
        return (w0, w1, w2, w3)


class TestRadix16Oracle(unittest.TestCase):
    # All 12 exact witnesses extracted from DNOS FORT-78 1.3.0 (USERS.NUM2O)
    R4_WITNESSES = [
        ('0.0',      (0x0000, 0x0000)),
        ('1.0',      (0x4110, 0x0000)),
        ('-1.0',     (0xC110, 0x0000)),
        ('0.5',      (0x4080, 0x0000)),
        ('-0.03125', (0xBF80, 0x0000)),
        ('100.0',    (0x4264, 0x0000)),
        ('0.1',      (0x4019, 0x999A)),
        ('3.5',      (0x4138, 0x0000)),
        ('-2.0',     (0xC120, 0x0000)),
        ('1.0E-10',  (0x386D, 0xF37F)),
    ]
    R8_WITNESSES = [
        ('0.1D0',    (0x4019, 0x9999, 0x9999, 0x999A)),
        ('1.0D0',    (0x4110, 0x0000, 0x0000, 0x0000)),
    ]

    def test_real4_dnos_witnesses(self):
        for lit, expected in self.R4_WITNESSES:
            with self.subTest(lit=lit):
                self.assertEqual(scsn_r16(lit, double=False), expected)

    def test_real8_dnos_witnesses(self):
        for lit, expected in self.R8_WITNESSES:
            with self.subTest(lit=lit):
                self.assertEqual(scsn_r16(lit, double=True), expected)


if __name__ == '__main__':
    unittest.main(verbosity=2)
