/* Bootstrap regression probe; not a FORTRAN compiler or target runtime.
 * Frederico Carlos Wilhelms; Academia Co-scientist / Academia.edu,
 * GPT-6.1 Sol, remote headless Linux, 2026-12-30. Original a99 credits retained.
 */
#include <stdio.h>
#include <inttypes.h>
#define MAIN 1
#include "a99.h"
int main(int argc, char **argv)
{
    struct { uint32_t before; a99_value value; uint32_t after; } guarded;
    int kind = 0;
    if (argc != 3) return 2;
    guarded.before = UINT32_C(0x12345678);
    guarded.value = -1;
    guarded.after = UINT32_C(0x87654321);
    passnr = 2;
    ensym = 1; /* slot zero means 'no symbol', as in a99 init() */
    enval = 1;
    if (argv[1][0] == 'e') kind = eval(argv[2], &guarded.value);
    else if (argv[1][0] == 'd') kind = dstow(argv[2], &guarded.value);
    else if (argv[1][0] == 'h') kind = hstow(argv[2], &guarded.value);
    else if (argv[1][0] == 'l') {
        enter(argv[2], -2, ABSTYP);
        kind = lookup(argv[2], &guarded.value) ? ABSTYP : 0;
    } else return 2;
    printf("{\"kind\":%d,\"value\":%" PRId32 ",\"canaries\":%d,"
           "\"int_bytes\":%lu,\"long_bytes\":%lu,\"pointer_bytes\":%lu,"
           "\"value_bytes\":%lu,\"wide_bytes\":%lu}\n", kind, guarded.value,
           guarded.before == UINT32_C(0x12345678) && guarded.after == UINT32_C(0x87654321),
           (unsigned long)sizeof(int), (unsigned long)sizeof(long),
           (unsigned long)sizeof(void*), (unsigned long)sizeof(a99_value),
           (unsigned long)sizeof(a99_wide));
    return 0;
}
