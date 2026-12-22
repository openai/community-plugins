"""Pip FC A. Component-side layout in KiCad mm from center. Negative Y points forward.

The 26 mm mount, basic processor interface and gyro lands adapt the Apache-2.0
Lantern design. Pip adds separate power and sensing, two serial links, an eye
supply, reset-state motor bias and a new placement and copper layout.
"""

from math import sqrt
from uuid import NAMESPACE_URL, uuid5

NAME = "pip-fc"
RADIUS = 26 / sqrt(2)
V, G, BAT, VIN = "V3P3", "GND", "VBAT_1S", "VIN_5V"
# One row per side of the LQFP64, starting at pin one.
MCU_PINS = """
VBAT PC13 PC14 PC15 PH0 PH1 NRST PC0 PC1 PC2 PC3 VSSA VDDA PA0 PA1 PA2
PA3 VSS VDD PA4 PA5 PA6 PA7 PC4 PC5 PB0 PB1 PB2 PB10 PB11 VCAP1 VDD
PB12 PB13 PB14 PB15 PC6 PC7 PC8 PC9 PA8 PA9 PA10 PA11 PA12 PA13 VCAP2 VDD
PA14 PA15 PC10 PC11 PC12 PD2 PB3 PB4 PB5 PB6 PB7 BOOT0 PB8 PB9 VSS VDD
""".split()  # noqa: SIM905
MCU_SIGNALS = {
    5: "HSE_IN",
    6: "HSE_OUT",
    7: "NRST",
    14: "VBAT_SENSE",
    16: "MSP_TX",
    17: "MSP_RX",
    20: "IMU_CS",
    21: "SPI1_SCK",
    22: "SPI1_MISO",
    23: "SPI1_MOSI",
    26: "IMU_INT1",
    28: "BOOT1",
    31: "VCAP1",
    42: "CRSF_TX",
    43: "CRSF_RX",
    46: "SWDIO",
    47: "VCAP2",
    49: "SWCLK",
    58: "MOTOR1",
    59: "MOTOR2",
    60: "BOOT0",
    61: "MOTOR3",
    62: "MOTOR4",
}
POWER = {"VBAT": V, "VDDA": V, "VDD": V, "VSSA": G, "VSS": G}
MCU_SIGNALS.update({i: POWER[p] for i, p in enumerate(MCU_PINS, 1) if p in POWER})
ST = "https://www.st.com/resource/en/datasheet/stm32f405rg.pdf"
TDK = "https://product.tdk.com/system/files/dam/doc/product/sensor/mortion-inertial/imu/data_sheet/ds-000347-icm-42688-p-v1.6.pdf"
TI = "https://www.ti.com/lit/ds/symlink/"
YXC = "https://datasheet.lcsc.com/lcsc/2403291505_YXC-X32258MOB4SI_C2682775.pdf"


def uid(key):
    return str(uuid5(NAMESPACE_URL, "pip/flight/" + key))


def outline():
    quarter = [
        (0, -RADIUS - 2.3),
        (1.63, -RADIUS - 1.63),
        (2.3, -RADIUS),
        (2.8, -16.2),
        (8.8, -12),
        (11.9, -11.9),
        (12, -8.8),
        (16.2, -2.8),
        (RADIUS, -2.3),
        (RADIUS + 1.63, -1.63),
    ]
    points = []
    for _ in range(4):
        points.extend(quarter)
        quarter = [(-y, x) for x, y in quarter]
    return points


# One pad per lead. Read the underside legend from below. Solder on top.
PADS = [
    ("MOTOR1", "M1", -0.8, -13.9),
    ("MOTOR2", "M2", -3.1, -12.9),
    ("MOTOR3", "M3", -5.4, -11.4),
    ("MOTOR4", "M4", -7.7, -10.5),
    (G, "G", -10.1, -10.3),
    ("CRSF_TX", "T1", 12.8, -4.2),
    ("CRSF_RX", "R1", 11.4, -6.5),
    (G, "G", 14.2, -2.0),
    ("SWDIO", "IO", 3.1, 12.9),
    ("SWCLK", "CK", 5.4, 11.4),
    ("NRST", "RST", 7.7, 10.5),
    (V, "REF", 10.1, 10.3),
    (G, "G", 10.1, 8.0),
    (BAT, "1S", 14.1, 1.85),
    (G, "G", 12.8, 4.2),
    ("MSP_TX", "T2", -9.3, 10.3),
    ("MSP_RX", "R2", -7.0, 10.3),
    (G, "G", -5.05, 12.35),
    (VIN, "5IN", 5.75, -11.4),
    (G, "G", 7.95, -10.5),
    (V, "EYE", 1.5, -13.9),
    (G, "G", 3.6, -12.8),
    (VIN, "5RX", 10.5, -9.55),
]

PARTS = {}


def part(ref, kind, value, footprint, position, nets, mpn="", maker="", source=""):
    if isinstance(nets, list):
        nets = {i: n for i, n in enumerate(nets, 1) if n}
    PARTS[ref] = {
        "kind": kind,
        "value": value,
        "footprint": footprint,
        "position": position,
        "nets": nets,
        "mpn": mpn,
        "maker": maker,
        "source": source,
    }


part(
    "U1",
    "MCU",
    "STM32F405RGT6",
    "Package_QFP:LQFP-64_10x10mm_P0.5mm",
    (-1.3, 0, 0),
    MCU_SIGNALS,
    "STM32F405RGT6",
    "STMicroelectronics",
    ST,
)
# Pin 1 at upper left. Leave optional reserved pins open. Pin 7 and unused FSYNC go low.
part(
    "U2",
    "IMU",
    "ICM-42688-P",
    "Pip:ICM-42688-P",
    (-2.2, 10.1, 0),
    [
        "SPI1_MISO",
        None,
        None,
        "IMU_INT1",
        V,
        G,
        G,
        V,
        G,
        None,
        None,
        "IMU_CS",
        "SPI1_SCK",
        "SPI1_MOSI",
    ],
    "ICM-42688-P",
    "TDK InvenSense",
    TDK,
)
part(
    "U3",
    "LDO",
    "TLV75533PDBVR",
    "Package_TO_SOT_SMD:SOT-23-5",
    (6.0, -7.0, 0),
    [VIN, G, VIN, None, V],
    "TLV75533PDBVR",
    "Texas Instruments",
    TI + "tlv755p.pdf",
)
part(
    "U4",
    "SENSE",
    "TPS22919DCKR",
    "Package_TO_SOT_SMD:SOT-363_SC-70-6",
    (9.5, 1.9, 180),
    [BAT, G, V, None, "VBAT_SW", "VBAT_SW"],
    "TPS22919DCKR",
    "Texas Instruments",
    TI + "tps22919.pdf",
)
part(
    "Y1",
    "XTAL",
    "8 MHz / 12 pF",
    "Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm",
    (-10.55, -1.7, -90),
    ["HSE_IN", G, "HSE_OUT", G],
    "X32258MOB4SI",
    "YXC",
    YXC,
)

CAPS = {
    "100n": "GRM188R71C104KA01D",
    "10n": "GRM188R71H103KA01D",
    "2u2": "GRM188R71A225KE15D",
    "4u7": "GRM188R61A475KE15D",
    "16p": "GRM1885C1H160JA01D",
    "1u": "GRM188R71A105KA61D",
    "10u": "GRM188R61A106KE69D",
}
for i, (value, net, x, y, a) in enumerate(
    [
        ("100n", V, -7.2, -7.7, 90),  # VDD64
        ("100n", V, -5.25, 8.3, -90),  # VDD19
        ("100n", V, 3.3, 8.3, -90),  # VDD32
        ("100n", V, 7.0, -3.9, 0),  # VDD48
        ("100n", V, -9.8, 2.0, 180),  # VDDA
        ("10u", V, 4.9, 8.3, -90),  # package bulk
        ("2u2", "VCAP1", 1.7, 8.3, -90),
        ("2u2", "VCAP2", 7.0, -2.3, 0),
        ("10n", V, -2.9, 13.5, -90),  # VDDIO
        ("100n", V, 0.6, 11.6, -90),  # IMU VDD
        ("2u2", V, -1.2, 13.7, -90),
        ("4u7", VIN, 3.0, -8.5, -90),
        ("4u7", V, 9.0, -6.7, -90),
        ("16p", "HSE_IN", -10.55, -4.75, 0),
        ("16p", "HSE_OUT", -13.1, 0.9, -90),
        ("100n", "NRST", -9.6, -6.45, 0),
        ("1u", V, -9.8, 3.6, 180),  # VDDA
        ("100n", V, -9.6, -8.05, 0),  # VBAT backup pin
        ("100n", "VBAT_SENSE", -9.8, 5.2, 180),
        ("1u", BAT, 12.25, 0, 90),
        ("100n", "VBAT_SW", 6.8, 2.0, 90),
    ],
    1,
):
    mpn = CAPS[value]
    part(
        f"C{i}",
        "C",
        value,
        "Capacitor_SMD:C_0603_1608Metric",
        (x, y, a),
        [net, G],
        mpn,
        "Murata",
        "https://www.murata.com/en-us/products/productdetail?partno=" + mpn,
    )
for i, (value, a, b, x, y, angle) in enumerate(
    [
        ("10k", V, "NRST", -13.95, -2.15, 90),
        ("10k", "BOOT0", G, -2.4, -8.4, 90),
        ("10k", "BOOT1", G, 7.45, 6.8, 0),
        ("10k", V, "IMU_CS", 6.95, 5.1, 0),
        ("10k", "VBAT_SW", "VBAT_SENSE", -9.8, 6.8, 0),
        ("10k", "VBAT_SENSE", G, -9.8, 8.4, 180),
        ("100k", "MOTOR1", G, 0.95, -10.0, -90),
        ("100k", "MOTOR2", G, -0.7, -10.0, -90),
        ("100k", "MOTOR3", G, -4.0, -8.65, -90),
        ("100k", "MOTOR4", G, -5.6, -8.65, -90),
    ],
    1,
):
    mpn = "RC0603FR-07" + value.upper() + "L"
    part(
        f"R{i}",
        "R",
        value,
        "Resistor_SMD:R_0603_1608Metric",
        (x, y, angle),
        [a, b],
        mpn,
        "Yageo",
        "https://www.yageo.com/en/Product/Index/rchip/generalpurpose",
    )
for i, (net, _, x, y) in enumerate(PADS, 1):
    part(f"TP{i}", "PAD", net, "Pip:Wire_land_1p5mm", (x, y, 0), [net])
for i, (x, y) in enumerate([(RADIUS, 0), (0, RADIUS), (-RADIUS, 0), (0, -RADIUS)], 1):
    part(f"H{i}", "HOLE", "3 mm", "Pip:Grommet_3mm", (x, y, 0), [])
