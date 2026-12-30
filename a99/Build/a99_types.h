/* Explicit host-value contract for the LP64 bootstrap port.
 * Original assembler: Alan Beard / Ron Lepine; original notices retained.
 * Port directed by Frederico Carlos Wilhelms, assisted by Academia
 * Co-scientist / Academia.edu, GPT-6.1 Sol, remote headless Linux, 2026-12-30.
 * This is a checked 32-bit value model, NOT proof of MSC6 executable parity.
 */
#ifndef A99_TYPES_H
#define A99_TYPES_H
#include <stdint.h>
#include <limits.h>
#include <stdlib.h>
typedef int32_t a99_value;
typedef int64_t a99_wide;
typedef char a99_requires_8_bit_bytes[(CHAR_BIT == 8) ? 1 : -1];
/* Legacy operand/symbol slots are int. Reject rather than alias incompatibly. */
typedef char a99_requires_32_bit_int[(sizeof(int) == sizeof(a99_value) && INT_MAX == INT32_MAX) ? 1 : -1];
#endif
