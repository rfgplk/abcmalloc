#!/bin/sh
set -eu
prefix=$(realpath "$1")
name=$2
dest=$(mktemp -d)
trap 'rm -rf "$dest"' EXIT

for mode in -DABCMALLOC_DISABLE -UABCMALLOC_DISABLE; do
  "${CXX:-g++}" -std=c++23 -O2 -fno-builtin "$mode" -I"$prefix/include" tests/abi/standalone.cpp -pthread -o "$dest/explicit"
  readelf -SW "$dest/explicit" | grep -Fq ".micron.$name "
  "$dest/explicit"
done

# check the actual provider since libc can satisfy missing allocation symbols
symbols=$(nm -D --defined-only "$prefix/lib/lib$name.so")
for fn in malloc calloc realloc free aligned_alloc posix_memalign memalign valloc pvalloc __boot_abcmalloc; do
  printf '%s\n' "$symbols" | grep -q " W $fn$" || { echo "missing weak symbol $fn" >&2; exit 1; }
done

# use the same c object for both links
"${CC:-gcc}" -std=c11 -O2 -fno-builtin -c tests/abi/standalone.c -o "$dest/caller.o"
"${CC:-gcc}" "$dest/caller.o" -L"$prefix/lib" -l"$name" -Wl,-rpath,"$prefix/lib" -o "$dest/shared"
"$dest/shared"
"${CXX:-g++}" "$dest/caller.o" "$prefix/lib/lib$name.a" -pthread -o "$dest/archive"
"$dest/archive"
