#!/usr/bin/env python3
"""build a standalone include tree and the hosted malloc libraries"""

import argparse
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
NAME = "abcmalloc"
DEFAULT = ROOT / "bin/standalone"
MICRON = "e9d603dae6c27f52ae223e9c85fdaf2657fd4b0f"
MICRON_URL = "https://github.com/rfgplk/micron.cpp.git"


def export(repo, url, revision, dest, paths):
    # use a local object if available without checking out a different branch
    with tempfile.TemporaryDirectory() as tmp:
        if not (repo / ".git").exists() or subprocess.run(
            ["git", "-C", repo, "cat-file", "-e", revision], stderr=subprocess.DEVNULL
        ).returncode:
            repo = Path(tmp)
            subprocess.run(["git", "init", "-q", "--bare", repo], check=True)
            subprocess.run(
                ["git", "-C", repo, "fetch", "-q", "--depth=1", url, revision],
                check=True,
            )
        with subprocess.Popen(
            ["git", "-C", repo, "archive", revision, *paths], stdout=subprocess.PIPE
        ) as proc:
            with tarfile.open(fileobj=proc.stdout, mode="r|") as files:
                files.extractall(dest, filter="data")
            if proc.wait():
                raise SystemExit(f"cannot export {revision} from {repo}")


def headers(stage, micron):
    include = stage / "include"
    paths = ["src", "external/x86", "external/arm"]
    if micron is None:
        export(
            ROOT.parent / "micron", MICRON_URL, MICRON, include, [*paths, "LICENSE_1_0.txt"]
        )
    else:
        for path in paths:
            shutil.copytree(micron / path, include / path)
        shutil.copyfile(micron / "LICENSE_1_0.txt", include / "LICENSE_1_0.txt")
    (include / "LICENSE_1_0.txt").rename(stage / "LICENSE_1_0.txt")
    shutil.copyfile(ROOT / "LICENSE", stage / "LICENSE")
    (include / "src").rename(include / "micron")

    # NOTE: relative includes in micron must reach the same allocator as the application
    backend = include / "micron/memory/allocation/abcmalloc"
    if backend.exists():
        shutil.rmtree(backend)
    shutil.copytree(ROOT / "src", backend)
    (include / f"{NAME}.hpp").write_text(
        "#pragma once\n#include <micron/memory/allocation/abcmalloc/cmalloc.hpp>\n"
    )


def libraries(stage):
    lib = stage / "lib"
    lib.mkdir()
    cxx = shlex.split(os.environ.get("CXX", "g++"))
    flags = shlex.split(os.environ.get("CXXFLAGS", ""))
    obj = lib / f"{NAME}.o"
    source = f"""#include <{NAME}.hpp>
#if defined(ABCMALLOC_DISABLE) || defined(__micron_sanitizer_owns_heap)
#error "the standalone libraries require the C allocation functions"
#endif
"""
    subprocess.run(
        [
            *cxx, "-std=c++23", "-O2", "-I", stage / "include", *flags,
            "-pthread", "-fPIC", "-fno-builtin", "-x", "c++", "-c", "-", "-o", obj,
        ],
        input=source,
        text=True,
        check=True,
    )
    ar = shlex.split(os.environ.get("AR", "ar"))
    subprocess.run([*ar, "rcs", lib / f"lib{NAME}.a", obj], check=True)
    subprocess.run(
        [
            *cxx, *flags, "-shared", "-pthread", "-Wl,-z,defs",
            obj, "-o", lib / f"lib{NAME}.so",
        ],
        check=True,
    )
    obj.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--prefix", type=Path, default=DEFAULT, help="dedicated installation directory"
    )
    parser.add_argument(
        "--micron", type=Path, help="use this local micron checkout without fetching"
    )
    parser.add_argument(
        "--headers-only", action="store_true", help="skip the hosted libraries"
    )
    args = parser.parse_args()
    prefix = args.prefix.resolve()
    if args.micron and not (args.micron / "src/version.hpp").is_file():
        parser.error("--micron expects the root of a micron checkout")
    marker = f".{NAME}-standalone"
    if prefix.exists() and not (prefix / marker).is_file() and (
        not prefix.is_dir() or any(prefix.iterdir())
    ):
        parser.error(f"choose an empty directory for {NAME} instead of {prefix}")
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp) / NAME
        headers(stage, args.micron)
        if not args.headers_only:
            libraries(stage)
        (stage / marker).touch()
        shutil.copytree(stage, prefix, dirs_exist_ok=True)
    print(f"installed {NAME} in {prefix}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, tarfile.TarError, subprocess.CalledProcessError) as error:
        raise SystemExit(f"{NAME}: {error}") from error
