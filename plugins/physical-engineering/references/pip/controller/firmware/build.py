"""Compile the private Pip target from pinned Betaflight sources. Never flashes hardware."""

import argparse
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
from check import HERE, check, require

REV = "0e533ba76cb9129458578f7fa2134df1449596ba"  # Betaflight 4.5.3
URL = "https://codeload.github.com/betaflight/betaflight/tar.gz/" + REV
SHA = "aef97a5a84a551b7002850ab7be960367930eb57b5faeb903cdbd5885c07eea1"
ARM = "arm-none-eabi-"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(*args):
    return subprocess.check_output(args, text=True).strip()


def inspect(elf, image, label):
    """Read back the actual HEX payload and compare it to the linked ELF."""
    require(
        image.read_text().startswith(":020000040800F2\n:10000000"), "Expected HEX at 0x08000000"
    )
    binary = elf.with_suffix(".bin")
    subprocess.run([ARM + "objcopy", "-O", "binary", elf, binary], check=True)
    subprocess.run(
        [ARM + "objcopy", "-I", "ihex", "-O", "binary", image, elf.parent / "hex.bin"], check=True
    )
    data = (elf.parent / "hex.bin").read_bytes()
    require(data == binary.read_bytes(), "HEX differs from the linked firmware")
    symbols = {}
    for row in run(ARM + "nm", elf).splitlines():
        fields = row.split()
        if len(fields) == 3 and fields[1].lower() in ("t", "w"):
            symbols[fields[2].split(".")[0]] = int(fields[0], 16)
    sp, reset = struct.unpack_from("<II", data)
    require(0x10000000 < sp <= 0x10010000 and sp % 8 == 0, "Unexpected CCM stack")
    require(
        reset == (symbols["Reset_Handler"] | 1) and 0x08008000 < reset < 0x08000000 + len(data),
        "Unexpected Thumb reset vector",
    )
    require(len(data) <= 1024 * 1024, "Image exceeds F405RG flash")
    for token in ("PIPF405", REV[:7], label):
        require(token.encode() + b"\0" in data, f"Missing firmware identifier {token}")
    # Link-time optimisation can inline code. These names apply to the pinned build.
    routines = ["icm426xxSpiDetect", "crsfFrameStatus", "pwmCompleteDshotMotorUpdate", "mixerQuadX"]
    for name in routines:
        require(name in symbols, f"Missing linked symbol {name}")
    return {"stack": hex(sp), "reset": hex(reset), "linked": routines, "span_bytes": len(data)}


def build(out, archive):
    check()
    compiler = run(ARM + "gcc", "--version").splitlines()[0]
    require(run(ARM + "gcc", "-dumpversion") == "10.3.1", "Use Arm GCC 10.3.1 for Betaflight 4.5.3")
    require(not out.exists(), "Choose a new output directory")
    # Upstream Make expects paths without spaces. Keep the final destination independent.
    with tempfile.TemporaryDirectory(prefix="pip-bf-") as tmp:
        stage = Path(tmp) / "release"
        source = stage / "source"
        source.mkdir(parents=True)
        upstream = source / "betaflight-4.5.3.tar.gz"
        if archive:
            shutil.copyfile(archive, upstream)
        else:
            subprocess.run(
                ["curl", "-fLsS", "--retry", "2", "--proto", "=https", URL, "-o", upstream],
                check=True,
            )
        require(digest(upstream) == SHA, "Unexpected Betaflight archive")
        with tarfile.open(upstream) as tar:
            tar.extractall(tmp, filter="data")
        tree = Path(tmp) / f"betaflight-{REV}"
        target = tree / "src/config/configs/PIPF405"
        target.mkdir(parents=True)
        shutil.copyfile(HERE / "config.h", target / "config.h")
        label = digest(target / "config.h")[:7]
        # Upstream make consults Git even when both revision strings are supplied.
        # Give the disposable source tree its own local metadata, independent of the caller.
        env = {k: os.environ[k] for k in ("PATH", "HOME", "TMPDIR") if k in os.environ}
        env.update(
            LC_ALL="C",
            TZ="UTC",
            SOURCE_DATE_EPOCH="1763894283",
            GIT_CONFIG_NOSYSTEM="1",
            GIT_CONFIG_GLOBAL=os.devnull,
        )
        subprocess.run(["git", "init", "-q"], cwd=tree, env=env, check=True)
        subprocess.run(
            [
                "git",
                "-c",
                "user.name=Pip",
                "-c",
                "user.email=build@example.invalid",
                "commit",
                "-q",
                "--allow-empty",
                "-m",
                "Local archive build",
            ],
            cwd=tree,
            env=env,
            check=True,
        )
        subprocess.run(
            [
                "make",
                "-j4",
                "hex",
                "CONFIG=PIPF405",
                "REVISION=" + REV[:7],
                "CONFIG_REVISION=" + label,
            ],
            cwd=tree,
            env=env,
            check=True,
        )
        elf = tree / "obj/main/betaflight_STM32F405_PIPF405.elf"
        image = stage / "pip-fc.hex"
        shutil.copyfile(tree / "obj/betaflight_4.5.3_STM32F405_PIPF405.hex", image)
        shutil.copyfile(elf, stage / "pip-fc.elf")
        evidence = inspect(elf, image, label)
        shutil.copyfile(tree / "LICENSE", stage / "COPYING")
        shutil.copyfile(HERE.parent / "design.py", source / "design.py")
        (source / "firmware").mkdir()
        for name in ("config.h", "setup.cli", "check.py", "build.py", "defaults.py"):
            shutil.copyfile(HERE / name, source / "firmware" / name)
        (source / "README.md").write_text(
            "# Rebuild PIPF405 offline\n\n"
            "Use Python 3.14, Git, GNU Make and Arm bare-metal GCC 10.3.1 on PATH. "
            "From this directory run the command below, then compare the new HEX with "
            "the original. Keep this source and COPYING with any distributed image.\n\n"
            "```sh\npython3.14 firmware/build.py ../../rebuilt --archive betaflight-4.5.3.tar.gz\n"
            "cmp ../pip-fc.hex ../../rebuilt/pip-fc.hex\n```\n\n"
            "This target needs hardware testing. Use the matching Pip revision A wiring "
            "and bench guide before connecting power. Keep the propellers off.\n"
        )
        files = {
            p.relative_to(stage).as_posix(): digest(p)
            for p in sorted(stage.rglob("*"))
            if p.is_file()
        }
        record = {
            "target": "PIPF405",
            "upstream": URL,
            "compiler": compiler,
            "source_date_epoch": 1763894283,
            "image_check": evidence,
            "hardware_tested": False,
            "sha256": files,
        }
        (stage / "build.json").write_text(json.dumps(record, indent=2) + "\n")
        shutil.copytree(stage, out)
    print(f"Verified firmware image in {out}. See source/README.md to rebuild.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument(
        "--archive", type=Path, help="local pinned source tarball for an offline build"
    )
    args = parser.parse_args()
    try:
        build(args.out.resolve(), args.archive)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))
