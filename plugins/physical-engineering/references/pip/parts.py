"""Pip's installed hardware and the actual fitted references on both PCBs."""

import csv

from assembly_catalog import build as catalog

BETA = "https://betafpv.com/products/"
DRIVE = "https://www.happymodel.cn/index.php/2018/07/31/teeny1s-6a-dshot-four-integrated-brushless-electrically-controlled-blheli_s-1s-traversing-machine-match/"
SCOPES = ["Aircraft", "Board components"]

# Quantities are installed counts. A pack can contain spares.
HARDWARE = [
    (
        "F1",
        "Print",
        "Guarded frame",
        1,
        "Make",
        "Clear the wire openings and check motor pilots.",
        "frame.stl",
    ),
    ("F2", "Print", "Hood", 1, "Make", "Rear entry for the eye board.", "hood.stl"),
    (
        "F3",
        "Print",
        "Removable saddle",
        1,
        "Make",
        "Holds the speed controller and battery.",
        "saddle.stl",
    ),
    (
        "FC",
        "Control",
        "Pip F405 rev A",
        1,
        "Fabricate",
        "Four layers, 0.80 mm nominal. Mount from below with the processor facing up. See Board components.",
        "controller.step",
    ),
    (
        "EYE",
        "Lighting",
        "Pip eyes rev A",
        1,
        "Fabricate",
        "Two layers, 1.60 mm nominal. Wire J1 to TP21 (+3.3 V) and TP22 (return).",
        "face.step",
    ),
    (
        "ESC",
        "Drive",
        "Happymodel Teeny1S 6A",
        1,
        "Source",
        "Four brushless channels, 1S, 16 mm square mounts. Confirm availability, height and DShot input levels before printing.",
        DRIVE,
    ),
    (
        "M",
        "Drive",
        "BETAFPV 0702SE II",
        4,
        "Source",
        "27000 KV, 1 mm shaft, 3 × M1.4 on a 6.6 mm circle. Confirm lead reach.",
        BETA + "0702-ii-brushless-motors",
    ),
    (
        "P",
        "Drive",
        "Gemfan 1219S",
        4,
        "Source",
        "Two CW and two CCW, 31 mm, three blades, 1 mm bore. Check the actual blade envelope.",
        BETA + "gemfan-1219s-3-blade-propellers-1-0mm-shaft",
    ),
    (
        "RX",
        "Radio",
        "BETAFPV ELRS Lite",
        1,
        "Source",
        "2.4 GHz flat antenna V1.2, 01070004_2. Feed 5 V. Cross TX and RX on UART1.",
        BETA + "elrs-lite-receiver",
    ),
    (
        "B",
        "Power",
        "BETAFPV LAVA 300 mAh",
        1,
        "Source",
        "1S LiHV, BT2.0. Check pack retention and connector clearance.",
        BETA + "lava-1s-300mah-75c-battery-5pcs",
    ),
    (
        "BAT",
        "Power",
        "BT2.0 whoop pigtail",
        1,
        "Source",
        "Size the harness for total pack current. Verify polarity. Split battery power at the ESC.",
        BETA + "bt2-0-1s-whoop-cable-pigtail",
    ),
    (
        "REG",
        "Power",
        "Pololu U1V10F5",
        1,
        "Source",
        "Item 2564, 5 V boost converter. Omit headers. Check loaded voltage and temperature.",
        "https://www.pololu.com/product/2564",
    ),
    (
        "H1",
        "Mounts",
        "M1.4 × 3 motor screw",
        12,
        "Check motor kit",
        "Verify thread depth before fitting. Keep tips clear of windings.",
        "assembly.step",
    ),
    (
        "H2",
        "Mounts",
        "M2 × 16 nylon bolt",
        4,
        "Source",
        "Head Ø3.8 × 1.3 mm. Check grip and thread engagement.",
        "assembly.step",
    ),
    (
        "H3",
        "Mounts",
        "M2 nylon nut",
        4,
        "Source",
        "4 mm across flats, 1.6 mm thick.",
        "assembly.step",
    ),
    (
        "H4",
        "Mounts",
        "Silicone isolator",
        4,
        "To drawing",
        "Ø2.1 bore, Ø2.9 neck, 0.8 mm groove, two Ø4.4 × 1.2 mm flanges. Verify compression.",
        "assembly.step",
    ),
    (
        "H5",
        "Mounts",
        "M1.6 × 4 forming screw",
        4,
        "Source",
        "ESC to saddle. Ø3.2 × 1.1 mm head. Test Ø1.3 pilots on a print coupon.",
        "saddle.step",
    ),
    (
        "H6",
        "Retention",
        "Insulating adhesive pad",
        2,
        "Cut",
        "6 × 6 × 0.5 mm. Check components on the underside.",
        "assembly.step",
    ),
    ("H7", "Retention", "Cell grip strip", 2, "Cut", "10 × 3 × 0.3 mm.", "assembly.step"),
    (
        "H8",
        "Retention",
        "Soft battery band",
        2,
        "Source",
        "2.5 × 0.35 mm modeled under tension. Check grip without crushing the cell.",
        "assembly.step",
    ),
    (
        "W1",
        "Wiring",
        "Insulated eye lead",
        2,
        "Cut",
        "30–32 AWG, ≤0.65 mm outside diameter. Allow slack beyond modeled lengths.",
        "assembly.step",
    ),
    (
        "W2",
        "Wiring",
        "Power, signal and service leads",
        "",
        "Select",
        "Size to measured current and route. Include common returns, strain relief and accessible SWD and setup leads.",
        "",
    ),
    (
        "H9",
        "Retention",
        "Wire ties and removable adhesive",
        "",
        "Select",
        "Restrain wires clear of rotors. Retain the face and hood after dry fit.",
        "",
    ),
]


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


# Roles describe this revision. Keep values, packages and order codes tied to
# the two KiCad exports, including when both boards use the same reference.
ROLES = {
    "FC": {
        "U1": "Flight processor",
        "U2": "Gyroscope and accelerometer",
        "U3": "3.3 V regulator",
        "U4": "Battery sense switch",
        "Y1": "Processor crystal",
        "R1": "Reset pull-up",
        "R2": "BOOT0 pull-down",
        "R3": "BOOT1 pull-down",
        "R4": "Gyro chip select pull-up",
        "R5": "Battery divider, upper leg",
        "R6": "Battery divider, lower leg",
        **{f"R{i + 6}": f"Motor {i} signal pull-down" for i in range(1, 5)},
        **{f"C{i}": "Processor supply bypass" for i in range(1, 5)},
        "C5": "Analog supply bypass",
        "C6": "Processor bulk capacitor",
        "C7": "Core regulator VCAP1",
        "C8": "Core regulator VCAP2",
        "C9": "Gyro I/O supply bypass",
        "C10": "Gyro supply bypass",
        "C11": "Gyro bulk capacitor",
        "C12": "5 V input bypass",
        "C13": "3.3 V output bypass",
        "C14": "Crystal input load",
        "C15": "Crystal output load",
        "C16": "Reset filter",
        "C17": "Analog supply bypass",
        "C18": "Backup pin bypass",
        "C19": "Battery reading filter",
        "C20": "Sense switch input bypass",
        "C21": "Sense switch output bypass",
    },
    "EYE": {
        "D1": "Left eye LED",
        "D2": "Right eye LED",
        "R1": "Left LED current limit",
        "R2": "Right LED current limit",
    },
}


def components(release, prefix, name):
    fitted = rows(release / "bom.csv")
    placements = rows(release / "placements.csv")
    by_ref = {p["Ref"]: p for p in placements}
    refs = {r["Reference"] for r in fitted}
    if (
        not refs
        or len(refs) != len(fitted)
        or len(by_ref) != len(placements)
        or refs != by_ref.keys()
    ):
        raise ValueError(f"{name} fitted references and placements disagree")
    for row in fitted:
        ref = row["Reference"]
        placement = by_ref[ref]
        footprint = row["Footprint"].split(":")[-1]
        if (placement["Val"], placement["Package"], placement["Side"]) != (
            row["Value"],
            footprint,
            "top",
        ):
            raise ValueError(f"{name} placement disagrees with the BOM at {ref}")
        if not row["MPN"] or not row["Manufacturer"]:
            raise ValueError(f"Missing part number or manufacturer for {name} {ref}")
        role = ROLES[prefix].get(ref)
        if not role:
            raise ValueError(f"Describe the function of {prefix}.{ref} in the parts list")
        value = row["Value"]
        part = role if value == row["MPN"] else f"{role} ({value})"
        details = [row["Manufacturer"], row["MPN"], footprint]
        spec = " · ".join(dict.fromkeys(details))
        yield (
            prefix + "." + ref,
            SCOPES[1],
            name,
            part,
            1,
            "each",
            "Fit",
            spec,
            row["Datasheet"],
        )


def write(eyes, controller, out):
    items = [
        (ref, SCOPES[0], group, part, qty, "each" if qty else "as needed", supply, note, source)
        for ref, group, part, qty, supply, note, source in HARDWARE
    ]
    items.extend(components(controller, "FC", "Controller"))
    items.extend(components(eyes, "EYE", "Eyes"))
    with (out / "bom.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(catalog.FIELDS)
        writer.writerows(items)
    parts = catalog.read_parts(out / "bom.csv", SCOPES)
    for row in parts:
        link = row["Source"]
        if link and not link.startswith("https://") and not (out / link).is_file():
            raise ValueError(f"Missing part drawing {link}")
    book = catalog.workbook_files(parts, "Pip / one prototype", SCOPES, {})
    catalog.write_workbook(out / "bom.xlsx", book)
