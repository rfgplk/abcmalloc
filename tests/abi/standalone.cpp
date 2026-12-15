// Distributed under the MIT License.
// See LICENSE for details.
#include <abcmalloc.hpp>
#include <cstdlib>

static_assert(MICRON_ABI == 9);

int
main()
{
  auto block = abc::balloc(97);
  if ( !block.ptr || block.len < 97 || !abc::is_present(block.ptr) )
    return 1;
  abc::dealloc(block.ptr, block.len);

  auto *ptr = static_cast<byte *>(std::malloc(4096));
  if ( !ptr )
    return 2;
  const bool owned = abc::is_present(ptr);
  std::free(ptr);
#ifdef ABCMALLOC_DISABLE
  return owned ? 3 : 0;
#else
  return owned ? 0 : 4;
#endif
}
