"""Run the linked parameter reset on an emulated Cortex-M4. No devices are modeled."""

import argparse
import struct
from pathlib import Path

from elftools.elf.elffile import ELFFile
from unicorn import UC_ARCH_ARM, UC_MODE_MCLASS, UC_MODE_THUMB, Uc
from unicorn.arm_const import (
    UC_ARM_REG_C1_C0_2,
    UC_ARM_REG_FPEXC,
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_SP,
    UC_CPU_ARM_CORTEX_M4,
)


def verify(path):
    cpu = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
    cpu.ctl_set_cpu_model(UC_CPU_ARM_CORTEX_M4)
    cpu.mem_map(0x08000000, 0x100000)  # flash
    cpu.mem_map(0x10000000, 0x10000)  # CCM
    cpu.mem_map(0x20000000, 0x20000)  # SRAM
    with path.open("rb") as stream:
        elf = ELFFile(stream)
        for segment in elf.iter_segments():
            if segment["p_type"] == "PT_LOAD" and segment["p_filesz"]:
                # Load both the flash image and initialized RAM as startup would.
                for address in ("p_paddr", "p_vaddr"):
                    cpu.mem_write(segment[address], segment.data())
        symbols = {
            s.name.split(".")[0]: s["st_value"]
            for s in elf.get_section_by_name(".symtab").iter_symbols()
        }

    stop = 0x080FFFF0
    cpu.reg_write(UC_ARM_REG_SP, int.from_bytes(cpu.mem_read(0x08000000, 4), "little"))
    cpu.reg_write(UC_ARM_REG_LR, stop | 1)
    cpu.reg_write(UC_ARM_REG_C1_C0_2, 0xF00000)  # enable floating point
    cpu.reg_write(UC_ARM_REG_FPEXC, 0x40000000)
    cpu.emu_start(symbols["pgResetAll"] | 1, stop, count=500000)
    if cpu.reg_read(UC_ARM_REG_PC) != stop:
        raise ValueError("Parameter reset failed to return")

    # Registry layout and field offsets below are specific to this 4.5.3 build.
    # Check these against src/main/{pg,config,io,flight} before changing versions.
    def group(name):
        record = cpu.mem_read(symbols[name + "_Registry"], 12)
        size, address = struct.unpack_from("<HxxI", record, 4)
        return bytes(cpu.mem_read(address, size & 0xFFF))

    def expect(name, offset, expected, meaning):
        wanted = bytes.fromhex(expected)
        actual = group(name)[offset : offset + len(wanted)]
        if actual != wanted:
            raise ValueError(
                f"{name}+{offset} ({meaning}) expected {expected}, read {actual.hex(' ')}"
            )
        print("PASS", meaning)

    expect("systemConfig", 13, "08", "8 MHz crystal")
    expect(
        "gyroDeviceConfig", 0, "00 02 01 14 00 00 20 02", "SPI1, PA4 select, PB0 interrupt, CW90"
    )
    expect("spiPinConfig", 0, "15 16 17 00 00", "PA5/6/7, SPI DMA options 0/0")
    expect("serialPinConfig", 0, "19 12", "TX on PA9 and PA2")
    expect("serialPinConfig", 11, "1a 13", "RX on PA10 and PA3")
    expect("serialConfig", 12, "40 00 00 00 00", "UART1 serial receiver")
    expect("rxConfig", 8, "09", "CRSF")
    expect("serialConfig", 24, "01 00 00 00 01 05", "UART2 MSP at 115200")
    expect("adcConfig", 0, "01 10", "battery on PA0")
    expect("adcConfig", 16, "01", "ADC1 DMA option 1")
    expect("voltageSensorADCConfig", 0, "14 0a 01", "2:1 battery scaling")
    expect("motorConfig", 2, "06 00 00 01 00 00 26 27 28 29", "one-way DShot300 burst on PB6–9")
    expect("motorConfig", 17, "00", "bitbang off")
    expect("timerIOConfig", 0, "26 01 00 27 01 00 28 01 00 29 01 ff", "TIM4 channels 1–4")
    expect("failsafeConfig", 7, "01", "DROP failsafe")
    expect("systemConfig", 15, "00", "stick arming disabled")
    if any(group("modeActivationConditions")):
        raise ValueError("Unexpected mode switch assignment")
    print("PASS no ARM switch assigned")
    expect("mixerConfig", 0, "03", "Quad X")
    # Throttle, roll, pitch and yaw coefficients in motor order, from the linked table.
    rows = list(struct.iter_unpack("<4f", cpu.mem_read(symbols["mixerQuadX"], 64)))
    if rows != [(1, -1, 1, -1), (1, -1, -1, 1), (1, 1, 1, 1), (1, 1, -1, -1)]:
        raise ValueError(f"Unexpected Quad X mixer {rows}")
    print("PASS Quad X mixer signs, rear right / front right / rear left / front left")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("elf", type=Path)
    verify(parser.parse_args().elf)
