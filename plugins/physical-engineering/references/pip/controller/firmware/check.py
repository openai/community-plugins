"""Cross-check the Pip target against the circuit and optionally the exported KiCad nets."""

import argparse
import csv
import re
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parent))
from design import MCU_PINS, PARTS

# Firmware setting, KiCad signal, processor package pin, other endpoint.
SIGNALS = (
    ("SPI1_SCK_PIN", "SPI1_SCK", 21, "U2.13"),
    ("SPI1_SDI_PIN", "SPI1_MISO", 22, "U2.1"),
    ("SPI1_SDO_PIN", "SPI1_MOSI", 23, "U2.14"),
    ("GYRO_1_CS_PIN", "IMU_CS", 20, "U2.12"),
    ("GYRO_1_EXTI_PIN", "IMU_INT1", 26, "U2.4"),
    ("UART1_TX_PIN", "CRSF_TX", 42, "TP6.1"),
    ("UART1_RX_PIN", "CRSF_RX", 43, "TP7.1"),
    ("UART2_TX_PIN", "MSP_TX", 16, "TP16.1"),
    ("UART2_RX_PIN", "MSP_RX", 17, "TP17.1"),
    ("ADC_VBAT_PIN", "VBAT_SENSE", 14, "R5.2"),
    ("MOTOR1_PIN", "MOTOR1", 58, "TP1.1"),
    ("MOTOR2_PIN", "MOTOR2", 59, "TP2.1"),
    ("MOTOR3_PIN", "MOTOR3", 61, "TP3.1"),
    ("MOTOR4_PIN", "MOTOR4", 62, "TP4.1"),
)


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def check(netlist=None):
    header = (HERE / "config.h").read_text()
    settings = dict(re.findall(r"^#define (\w+) +(\w+)", header, re.MULTILINE))
    expected = {
        "FC_TARGET_MCU": "STM32F405",
        "SYSTEM_HSE_MHZ": "8",
        "GYRO_1_SPI_INSTANCE": "SPI1",
        "GYRO_1_ALIGN": "CW90_DEG",
        "SERIALRX_UART": "SERIAL_PORT_USART1",
        "SERIALRX_PROVIDER": "SERIALRX_CRSF",
        "MSP_UART": "SERIAL_PORT_USART2",
        "DEFAULT_VOLTAGE_METER_SCALE": "20",
        "DEFAULT_MOTOR_DSHOT_SPEED": "PWM_TYPE_DSHOT300",
        "DEFAULT_DSHOT_BURST": "DSHOT_DMAR_ON",
        "DEFAULT_DSHOT_BITBANG": "DSHOT_BITBANG_OFF",
        "DEFAULT_DSHOT_TELEMETRY": "DSHOT_TELEMETRY_OFF",
        "SPI1_RX_DMA_OPT": "0",
        "SPI1_TX_DMA_OPT": "0",
        "ADC1_DMA_OPT": "1",
    }
    for key, value in expected.items():
        require(settings.get(key) == value, f"Pip revision A expects {key} {value}")
    for feature in ("USE_GYRO_SPI_ICM42688P", "USE_ACC_SPI_ICM42688P"):
        require(f"#define {feature}" in header.splitlines(), f"Missing {feature}")
    timer = re.findall(r"TIMER_PIN_MAP\((\d), (PB\d), (\d), +(-?\d)\)", header)
    require(
        timer == [(str(i), f"PB{i + 6}", "1", "0" if i < 3 else "-1") for i in range(4)],
        "Expected TIM4 CH1–4 on PB6–9 in motor order",
    )
    require(PARTS["U2"]["position"][2] == 0, "Recheck gyro orientation")
    pins = {f"{ref}.{pin}": net for ref, p in PARTS.items() for pin, net in p["nets"].items()}
    values = {ref: p["value"] for ref, p in PARTS.items()}
    boards = [(pins, values)]
    if netlist:
        actual = {}
        for net in ET.parse(netlist).findall("nets/net"):
            for node in net.findall("node"):
                key = f"{node.get('ref')}.{node.get('pin')}"
                require(key not in actual, f"Repeated KiCad pin {key}")
                actual[key] = net.get("name").lstrip("/")
                if node.get("ref") == "U1":
                    require(
                        node.get("pinfunction") == MCU_PINS[int(node.get("pin")) - 1],
                        f"Unexpected MCU pin function on {key}",
                    )
        with (netlist.parent / "release/placements.csv").open(
            encoding="utf-8-sig", newline=""
        ) as stream:
            placed = {r["Ref"]: r for r in csv.DictReader(stream)}
        require(
            placed["U2"]["Side"] == "top" and float(placed["U2"]["Rot"]) == 0,
            "Recheck the installed gyro orientation",
        )
        boards.append((actual, {ref: p["Val"] for ref, p in placed.items()}))
    for pins, values in boards:
        for key, net, pin, other in SIGNALS:
            require(settings.get(key) == MCU_PINS[pin - 1], f"{key} must use U1 pin {pin}")
            require(pins.get(f"U1.{pin}") == pins.get(other) == net, f"Check {net} to {other}")
        for ref, net in {
            "R6.1": "VBAT_SENSE",
            "R6.2": "GND",
            "R5.1": "VBAT_SW",
            "U1.46": "SWDIO",
            "U1.49": "SWCLK",
            "TP9.1": "SWDIO",
            "TP10.1": "SWCLK",
        }.items():
            require(pins.get(ref) == net, f"Check {ref} on {net}")
        for ref, value in {
            "U1": "STM32F405RGT6",
            "U2": "ICM-42688-P",
            "Y1": "8 MHz / 12 pF",
            "R5": "10k",
            "R6": "10k",
        }.items():
            require(values.get(ref) == value, f"Recheck {ref} for firmware compatibility")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "netlist", nargs="?", type=Path, help="fc/netlist.xml from the controller build"
    )
    args = parser.parse_args()
    check(args.netlist)
    print(
        "Target matches design pins and settings"
        + (" and exported KiCad nets and placements." if args.netlist else ".")
    )
