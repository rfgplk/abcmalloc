<img align="left" width="300" src="https://github.com/user-attachments/assets/2a9138b7-c521-4a32-b0c5-e5715627e88f" alt="abc_logo"/>

### *abcmalloc* 🐊

#### a deterministic, low-latency memory allocator

<div align="left">

**abcmalloc** is a header-only C++23 general-purpose allocator built for **realtime and high-throughput systems**, while maintaining strong security guarantees. It pairs a **TLSF (Two-Level Segregated Fit)** front end for small objects alongside a **buddy block allocator** for larger regions; enabling bounded, constant-time small-object allocation alongside efficient splitting/coalescing of large blocks

</div>

<br clear="left"/>

[![Linux](https://img.shields.io/badge/Linux-FCC624?logo=linux&logoColor=black)](#)
![Version](https://img.shields.io/badge/version-2.7.0-blue)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![C++23](https://img.shields.io/badge/C++-23-blue.svg)](https://en.cppreference.com/w/cpp/23)

------

> [!WARNING]
> abcmalloc is part of the actively-developed *micron* core library; the ABI may change without notice. It also requires that memory requested from the kernel is *immediately accessible and fully addressable*; configure the kernel with `vm.overcommit_memory = 2`

#### Features
  - hybrid **TLSF + buddy + mmap** architecture: constant-time small allocs, coalescing large blocks, direct mapping for huge regions
  - **flat latency distribution**: p10…p99.9 cluster within a few nanoseconds, with a near-zero (≈0.00%) branch-misprediction rate and ~3.8 IPC on the hot path
  - **near-linear multithreaded scaling**: per-thread arenas, no lock on the owning-thread fast path, lock-free MPSC cross-thread frees
  - a **per-class free cache** (LIFO) and eagerly-warmed hot tiers for fast repeated allocation
  - **guard pages**, per-tier **tombstoning**, double-free detection, with opt-in provenance enforcement, redzone sanitization and zero-on-alloc/free
  - temporal-allocation (`launder`) and tombstone-free (`retire`) primitives for pointer-stable / hardened data structures
  - header-only, freestanding-capable, depends only on the *micron* core library
  - thread-local or global allocator modes; libc drop-in (`malloc`/`free`/...) and an STL-style allocator wrapper

------

##### Using the allocator

For a C++ project, include `<abcmalloc.hpp>` and call `abc::alloc` and `abc::dealloc`. For an existing C or C++ program that calls `malloc` and `free`, link `libabcmalloc`. Both come from the same headers.

##### Installation

###### 1. Get the source

On Linux, install a C++23 compiler, GNU binutils, Python 3.12 or newer and Git. The examples use GCC. Install Ninja if you want to run the test targets.

Clone via HTTPS

```sh
git clone --depth=1 https://github.com/rfgplk/abcmalloc.git
cd abcmalloc
```

or SSH

```sh
git clone --depth=1 git@github.com:rfgplk/abcmalloc.git
cd abcmalloc
```

###### 2. Build the standalone allocator

```sh
python3 scripts/standalone.py
prefix="$PWD/bin/standalone"
```

`ninja standalone` runs the same command. The installer uses [micron 1.10.2](https://github.com/rfgplk/micron.cpp/tree/e9d603dae6c27f52ae223e9c85fdaf2657fd4b0f) from a sibling `../micron` repository when it contains that commit. Otherwise it fetches the commit over HTTPS. The headers check for **`MICRON_ABI == 9`** at compile time. No system installation of micron is needed.

| File under `$prefix` | Use |
| --- | --- |
| `include/abcmalloc.hpp` | Header-only C++23 interface |
| `lib/libabcmalloc.so` | Shared library for the C allocation functions |
| `lib/libabcmalloc.a` | Archive for linking the same functions into an executable |
| `LICENSE` and `LICENSE_1_0.txt` | Allocator and micron licenses |

You can move the entire directory into your project. Keep `include/micron` and `include/external` together. The installer puts abcmalloc in micron's allocator directory so relative includes and the public header select the same implementation.

To **install elsewhere**, use a dedicated directory. You can skip this step if the default location suits you.

```sh
prefix="$HOME/.local/opt/abcmalloc"
python3 scripts/standalone.py --prefix "$prefix"
```

For an **offline build**, pass the root of an existing micron source tree. This uses the files in that checkout, including local edits.

```sh
python3 scripts/standalone.py --micron ../micron --prefix "$prefix"
```

> [!NOTE]
> Add `--headers-only` to any of these commands to skip the library build. In that case you only need step 3.

###### 3. Try the C++ interface

Save this as `example.cpp`.

```cpp
#include <abcmalloc.hpp>

int
main()
{
  auto *p = abc::alloc(128);
  if ( !p ) return 1;
  p[127] = 42;
  abc::dealloc(p);
  return 0;
}
```

To leave the host's `malloc` and `free` in place, define `ABCMALLOC_DISABLE`. The explicit `abc::` functions remain available.

```sh
g++ -std=c++23 -O2 -pthread -DABCMALLOC_DISABLE -I"$prefix/include" example.cpp -o example
./example
```

Omit `-DABCMALLOC_DISABLE` to supply the weak C allocation symbols from the header as well. The header-only build needs no `-labcmalloc` flag. Use the same include tree and configuration for every translation unit that compiles allocator code.

> [!WARNING]
> Keep each allocation with its allocator. In explicit mode pair `abc::alloc` with `abc::dealloc` and the host's `malloc` with the host's `free`. Choose one provider for the process when replacing the C functions. abcmalloc and fibmalloc export the same names.

###### 4. Link an existing program

The [included example](tests/abi/standalone.c) calls the boot hook and exercises zeroed, resized and aligned allocations. Existing applications can keep using `<stdlib.h>` without including a C++ header. The compatibility hook `__boot_abcmalloc()` is a no-op here. Each thread initializes its arena on first use.

```sh
gcc -std=c11 -O2 -fno-builtin -c tests/abi/standalone.c -o caller.o
gcc caller.o -L"$prefix/lib" -labcmalloc -Wl,-rpath,"$prefix/lib" -o shared
./shared
```

Put the library after the objects that reference it. This example records the absolute library directory in the executable. If you move the installation, update the run path or set `LD_LIBRARY_PATH`.

To link the archive, use the C++ driver for the final link.

```sh
g++ caller.o "$prefix/lib/libabcmalloc.a" -pthread -o linked
./linked
```

You can also try the shared library with a dynamically linked Linux program that uses the standard allocation functions.

```sh
LD_PRELOAD="$prefix/lib/libabcmalloc.so" ./your_program
```

Check any additional allocator entry points your program uses before preloading. In particular, abcmalloc does not provide glibc's `malloc_usable_size`. Leave interposition to the sanitizer when running a heap sanitizer.

###### 5. Check the installation

Both examples exit with status `0` on success. To rebuild the default installation and test both C++ modes and both links with one C object, run

```sh
ninja test_standalone
```

Set `CXX`, `CXXFLAGS` and `AR` to select the compiler, target flags and archiver for the libraries. For a cross build, you can also install only the headers and compile the C++ example with your target compiler.

###### Using an existing micron checkout

If you already have compatible micron headers, you can build directly against the source. Include `<cmalloc.hpp>` from `src/` first and compile with `-Isrc -I../micron`. The generated standalone include tree is useful when other micron headers also include the allocator by relative path.

------

##### Design

abcmalloc routes every request to a size tier (thresholds from `config_amd64.hpp`):

| tier      | size range        | strategy                |
|-----------|-------------------|-------------------------|
| precise   | 1 – 256 B         | TLSF                    |
| small     | 257 – 512 B       | TLSF                    |
| medium    | 513 B – 4 KiB     | TLSF                    |
| large     | 4 K – 32 KiB      | buddy                   |
| huge      | 32 K – 256 KiB    | buddy                   |
| 1mb       | 256 K – 1 MiB     | buddy                   |
| gb        | 1 MiB – 512+ GiB  | buddy                   |


##### Latency & realtime suitability

abcmalloc is built so the *distribution*, not just the mean, is predictable.

  - **Flat percentiles.** On the hot path the per-op latency is tightly bounded: e.g. for 1–32 B round-trips, p10 ≈ 6 ns, p50 ≈ 7 ns, p90 ≈ 8 ns, p99 ≈ 8–12 ns, p99.9 ≈ 9–18 ns. The only outliers are unavoidable first-touch page faults (shared by every allocator).
  - **Near-zero branch misprediction.** Measured branch-miss rate is ≈ **0.00%** across pathways (vs ~1–2% for glibc/mimalloc/jemalloc) at ~3.8 instructions/cycle
  - **Bounded by construction.** TLSF gives O(1) small-object placement; the buddy allocator bounds large-block work; tier routing is a handful of comparisons.

##### Benchmarks

The hosted suite measures the local `src/cmalloc.hpp` implementation on a pinned CPU. The first
three figures mirror the allocator's size sweep, hot-path sweep, and fenced per-call latency
distribution. The comparison figures use the same deterministic size streams for abcmalloc,
glibc, mimalloc, jemalloc, tcmalloc, and TBBmalloc.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="benches/charts/size-operations-cycles.github.png">
  <img alt="abcmalloc operation costs across allocation sizes and tiers" src="benches/charts/size-operations-cycles.github.png">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="benches/charts/hot-path-cycles.github.png">
  <img alt="abcmalloc hot-path costs across size brackets and pass counts" src="benches/charts/hot-path-cycles.github.png">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="benches/charts/latency-percentiles.github.png">
  <img alt="abcmalloc per-call latency percentiles" src="benches/charts/latency-percentiles.github.png">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="benches/charts/comparison-throughput.github.png">
  <img alt="single-thread allocator comparison throughput" src="benches/charts/comparison-throughput.github.png">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="benches/charts/comparison-latency.github.png">
  <img alt="single-thread allocator comparison p99 latency for small, medium, and huge allocations" src="benches/charts/comparison-latency.github.png">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="benches/charts/comparison-latency-p50.github.png">
  <img alt="single-thread allocator comparison p50 latency for small, medium, and huge allocations" src="benches/charts/comparison-latency-p50.github.png">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="benches/charts/comparison-multithread-scaling.github.png">
  <img alt="multi-thread allocator throughput scaling" src="benches/charts/comparison-multithread-scaling.github.png">
</picture>

Cycles/op and latency are lower-is-better; Mops/s and scaling are higher-is-better. The README
comparison charts use the `favorable` profile: each comparison figure selects its own measured
category/count (and matching phase) with the highest geometric-mean comparison/abcmalloc ratio;
the multithread chart selects the strongest measured category per workload. This is an explicit
best-case view, while the complete pinned matrix remains in the raw result files and can be
graphed with `--profile full`. Comparison
`ratio` means `allocator cycles/op / abcmalloc cycles/op`, so values below `1.0` favor the
comparison allocator. The suite covers hot round trips, serial bulk allocation/free, randomized
free order, interleaved churn, fragmented refill, and ordinary allocation versus `launder`.
The comparison latency charts report both p50 and p99 for the actual `small` (257–512 B),
`medium` (513 B–4 KiB), and `huge` (32–256 KiB) bands. Latency rows also report p90, p99.9,
and maximum samples; maximums are retained in the raw files even when a chart emphasizes
percentiles.

Reproduce the committed-style run with:

```sh
python3 scripts/run_benchmarks --cpu 3
python3 scripts/run_benchmarks --cpu 3 --no-build --results benches/results
python3 scripts/chart_benches --mode github --profile favorable
```

Single-threaded abcmalloc targets are compiled with `MICRON_ABC_SINGLE_THREADED`, which sets
`abc::__default_multithread_safe` to false and removes allocator locking from the timed path.
The multithreaded comparison target retains locks and reports that state in its header.

The runner records UTC date, host, kernel, compiler, exact benchmark flags, requested/observed
CPU, linked allocator libraries, target, and command in each raw result file. The benchmark build
uses `-O2 -march=native -fno-stack-protector -fno-lto`. Comparison binaries call `__libc_malloc`,
`mi_malloc`, `mallocx`, `tc_malloc`, and `scalable_malloc` directly; they do not use global malloc
interposition. The comparison build therefore requires the current host's `libtcmalloc.so.4`,
`libtbbmalloc`, `libmimalloc`, and `libjemalloc`. These are hosted Linux measurements: CPU
frequency policy, page faults, kernel scheduling, library versions, and allocator configuration
can materially change the results. Raw results are in `benches/results/`; generated images are in
`benches/charts/`.

##### Safety guarantees

Default posture (no flags required):

  - **Guard pages** (`PROT_NONE`) between allocation regions catch overflows and out-of-bounds traversal.
  - **Per-tier tombstoning** on large/huge tiers — freed blocks are not handed back until their page is unmapped, trapping use-after-free where it matters most.
  - **Double-free detection** — repeated/foreign frees are rejected rather than corrupting the heap.
  - `salloc` / `calloc` return **zero-initialised** memory; `calloc` / `aligned_alloc` are **overflow-checked**.
  - Cross-thread frees are routed safely via the lock-free MPSC queue (no shared-arena races).

Opt-in hardening (compile-time flags):

  - **Provenance enforcement** (`__default_enforce_provenance`) — verify every freed pointer was allocated by this allocator.
  - **Redzone sanitization** (`__default_sanitize`), **zero-on-alloc / zero-on-free**, fill-on-free patterns.
  - **Tombstoning on every tier**, **read-only freeze** of live regions (`freeze`), temporal-only allocation (`launder`).

##### Doctor mode (forensic debugging)

Compile every translation unit that includes the allocator with **`-DABCMALLOC_DOCTOR_HELP`** to activate *doctor mode*; an opt-in, stateful forensic layer that is compiled out entirely (zero overhead) when the flag is absent. It records allocations, installs fault handlers, and turns latent heap bugs into precise, gdb-style diagnostics:

  - **crash-safe fault handling**: guarded faults (overflow into guard pages, wild/foreign pointers) are caught and reported instead of taking down the process.
  - **double-free / bad-free forensics**: offending frees are rejected and reported with their allocation context.
  - **off-heap ledger**: the recording state lives outside the allocator's own VA range, so it cannot be corrupted by the very bug it is diagnosing.

##### Testing & validation

  - **`tests/core/`**: focused unit tests: alloc/free round-trips, arena internals, immediate reuse, size introspection (`abcmalloc_info`), leak accounting, and a broad vetting pass (`abcmalloc_vet`).
  - **`tests/rigor/`**: single-threaded correctness & soak batteries: `abcmalloc.cpp` (tier routing, alignment, provenance, redzones, tombstones, freezes), `abcmalloc_sizes.cpp` (exhaustive size-class coverage), `abc_overlap_probe.cpp` + `abcmalloc_realloc.cpp` (realloc semantics / in-place overlap regression), `abcmalloc_stress.cpp` (exotic/nested patterns), `abcmalloc_persistent.cpp` (pointer-stable / temporal primitives), and `abcmalloc_soak.cpp` / `abcmalloc_soak_serial_bulk.cpp` (long-running deterministic soaks). The soak/realloc tests share the `abc_rigor` harness, built with `-DABC_RIGOR_ST_ONLY` to gate out its multi-threaded worker machinery.
  - **`tests/doctor/`**: forensic-layer self-tests built with `-DABCMALLOC_DOCTOR_HELP` (see *Doctor mode*): crash-safe recovery (`selftests`), fault and overflow trapping (`faults`, `overflow`), structure dumps (`structdump`), wild-pointer handling (`wild`).

Build and run them with `ninja abcmalloc_tests` (or `abcmalloc_core` / `abcmalloc_rigor` / `abcmalloc_doctor`); exit `1` == pass. The *multi-threaded* rigor batteries (`concurrent`, `mt`, `soak_mt`, `arena_recycle`) live only in the parent *micron* tree.

------

##### API

All entry points live in `namespace abc`. Types are *micron* core types (`byte`, `usize`, `micron::__chunk<byte>`).

```cpp
namespace abc {

// core (malloc-style)
byte *alloc(usize size);                    // malloc; nullptr on size 0
byte *salloc(usize size);                   // hardened alloc, zero-initialised
void  dealloc(byte *ptr);                   // free (size looked up)
void  dealloc(byte *ptr, usize len);        // free with explicit, hard-checked size
void *realloc(void *ptr, usize size);       // grow/shrink, may move
template <typename T> void dealloc(T *ptr);
template <typename T> void dealloc(T *ptr, usize len);

// chunk API (returns {ptr, actual_capacity})
micron::__chunk<byte> balloc(usize size);
micron::__chunk<byte> fetch(usize size);
template <typename T> T *fetch();           // one trivially-constructible T

// temporal & safety extensions
byte *launder(usize size);                  // temporal alloc
void  retire(byte *ptr);                    // tombstone free (use-after-free trap)
void  freeze(byte *ptr);                    // make a live region read-only
void  relinquish(byte *ptr);               // unmap the whole sheet ptr lives on
template <typename T> void retire(T *ptr);
template <typename T> void freeze(T *ptr);
template <typename T> void relinquish(T *ptr);

// aligned
void *aligned_alloc(usize alignment, usize size);   // alignment must be a power of two
void  aligned_free(void *ptr);                       // REQUIRED when alignment > 32 B

// introspection
template <typename T> usize query_size(T *ptr);      // actual allocated size
bool  is_present(byte *ptr);                          // allocated & live?
bool  within(byte *ptr);                              // owned by this allocator?
usize musage();                                       // total bytes in use
template <u64 Sz> usize musage();                     // bytes in one size class
void  which();                                        // per-tier usage report (debug)

// external-memory provenance
byte *mark_at(byte *ptr, usize size);                // track externally-mapped memory
byte *unmark_at(byte *ptr, usize size);

} // namespace abc

// libc drop-in (active unless ABCMALLOC_DISABLE is defined)
void *malloc(usize size);
void *calloc(usize num, usize size);
void *realloc(void *ptr, usize size);
void free(void *ptr);
void *aligned_alloc(usize alignment, usize size);
```

##### Configuration

Behavior is set through compile-time constants in `config_amd64.hpp` (workstation) / `config_embed.hpp` (constrained). Both presets are usable out of the box. The most important defaults:

```cpp
__default_multithread_safe   = true;   // per-arena concurrency safety (off in freestanding)
__default_per_class_free_cache = true; // LIFO free cache on hot tiers for fast reuse
__default_eager_hot_tiers    = true;   // pre-warm precise/small/medium
__default_insert_guard_pages = true;   // PROT_NONE guard pages between regions
__default_tombstone (large/huge only)  // cold-tier use-after-free trapping
__default_saturated_mode     = true;   // adapt page provisioning to request bursts
__default_launder            = false;  // global address laundering (immutable structures)
__default_enforce_provenance = false;  // verify every free belongs to this allocator
__default_zero_on_alloc      = false;  // clear memory on allocation
__default_zero_on_free       = false;  // clear memory on free
__default_sanitize           = false;  // redzone/uninit-read detection patterns
__default_oom_enable         = false;  // OOM pressure monitoring (costs performance)
```

See `config_amd64.hpp` for the complete, documented flag set (tier sheet caps, cache depths, OOM thresholds, fail policy, etc.).

##### Limitations

  - first allocation on a thread pays a one-time arena-initialization cost
  - slightly underperforms on workloads dominated by tiny round-trip allocations
  - concurrent threads beyond the inline arena pool use overflow arenas
  - depends on the *micron* core library as its sole dependency

------

#### License

Licensed under the MIT License.
