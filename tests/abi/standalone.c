// Distributed under the MIT License.
// See LICENSE for details.
#define _POSIX_C_SOURCE 200112L
#include <stdint.h>
#include <stdlib.h>

extern void __boot_abcmalloc(void);

int
main(void)
{
  __boot_abcmalloc();
  unsigned char *p = calloc(32, 1);
  if ( !p || p[31] )
    return 1;
  p[31] = 42;
  unsigned char *q = realloc(p, 8192);
  if ( !q ) {
    free(p);
    return 2;
  }
  if ( q[31] != 42 )
    return 3;
  free(q);

  void *aligned = NULL;
  if ( posix_memalign(&aligned, 4096, 513) || !aligned || (uintptr_t)aligned % 4096 )
    return 4;
  free(aligned);
  return 0;
}
