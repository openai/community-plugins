"""Editable KiCad sheet with a direct five-wire motion interface and named harness nets."""

import json

from design import BAT, MCU_PINS, NAME, PARTS, VIN, G, uid

# Order determines vertical pin locations. Both ends of the SPI bus share the same grid.
MCU_RIGHT = [
    20,
    21,
    23,
    22,
    26,
    58,
    59,
    61,
    62,
    42,
    43,
    16,
    17,
    46,
    49,
    7,
    60,
    28,
    5,
    6,
    14,
    31,
    47,
    1,
    13,
    19,
    32,
    48,
    64,
    12,
    18,
    63,
]
MCU_LEFT = sorted(set(range(1, 65)) - set(MCU_RIGHT))
PINS = {
    "MCU": MCU_PINS,
    "IMU": [
        "SDO",
        "RESV",
        "RESV",
        "INT1",
        "VDDIO",
        "GND",
        "RESV",
        "VDD",
        "FSYNC",
        "RESV",
        "RESV",
        "CS",
        "SCLK",
        "SDI",
    ],
    "LDO": ["IN", "GND", "EN", "NC", "OUT"],
    "SENSE": ["IN", "GND", "ON", "NC", "QOD", "OUT"],
    "XTAL": ["X1", "CASE", "X2", "CASE"],
    "C": ["~", "~"],
    "R": ["~", "~"],
    "PAD": ["~"],
    "HOLE": [],
    "FLAG": ["~"],
}
SIDES = {
    "MCU": (MCU_LEFT, MCU_RIGHT),
    "IMU": ([12, 13, 14, 1, 4, None, 2, 3], [5, 8, 6, 7, 9, None, 10, 11]),
    "LDO": ([1, 3, 2], [5, None, 4]),
    "SENSE": ([1, 3, 2], [6, 5, 4]),
    "XTAL": ([1, 2], [3, 4]),
    "C": ([1], [2]),
    "R": ([1], [2]),
    "PAD": ([1], []),
    "HOLE": ([], []),
    "FLAG": ([1], []),
}
# Pin types participate in native ERC. Unused MCU ports and reserved IMU lands are marked NC.
TYPES = {
    "MCU": {
        **dict.fromkeys((1, 13, 19, 32, 48, 64, 12, 18, 63), "power_in"),
        7: "input",
        60: "input",
        31: "power_out",
        47: "power_out",
    },
    "IMU": {
        1: "output",
        4: "output",
        5: "power_in",
        6: "power_in",
        8: "power_in",
        9: "input",
        12: "input",
        13: "input",
        14: "input",
    },
    "LDO": {1: "power_in", 2: "power_in", 3: "input", 4: "no_connect", 5: "power_out"},
    "SENSE": {1: "power_in", 2: "power_in", 3: "input", 4: "no_connect", 6: "power_out"},
    "FLAG": {1: "power_out"},
}
q = json.dumps


def xy(x, y):
    return f"{x:.4f} {y:.4f}"


def font(size=1.05, hide=False, justify=""):
    adj = f"(justify {justify})" if justify else ""
    return f"(effects(font(size {size} {size})){adj}{'(hide yes)' if hide else ''})"


def prop(key, value, x=0, y=0, hide=True):
    return f"(property {q(key)} {q(value)} (at {xy(x, y)} 0){font(1.1, hide)})"


def shape(kind, name):
    simple = kind in {"C", "R", "PAD", "HOLE", "FLAG"}
    w = 2.54 if simple else 12.7
    h = 1.15 if simple else len(SIDES[kind][0]) * 1.27 + 0.9
    lines = []
    if kind == "C":
        for x in (-0.48, 0.48):
            lines.append(
                f"(polyline(pts(xy {x} -1.2)(xy {x} 1.2))(stroke(width .28)(type default))(fill(type none)))"
            )
    elif kind in ("HOLE", "FLAG", "PAD"):
        lines.append(
            "(circle(center 0 0)(radius 1.08)(stroke(width .25)(type default))(fill(type none)))"
        )
    else:
        lines.append(
            f"(rectangle(start {-w} {h})(end {w} {-h})(stroke(width .25)(type default))(fill(type background)))"
        )
    coords = {}
    for side, nums in zip((-1, 1), SIDES[kind]):
        for i, n in enumerate(nums):
            if not n:
                continue
            x = side * (w + 2.54)
            y = (len(nums) - 1 - 2 * i) * 1.27
            typ = TYPES.get(kind, {}).get(n, "bidirectional" if kind == "MCU" else "passive")
            length = {"C": 4.6, "PAD": 4, "FLAG": 4}.get(kind, 2.54)
            lines.append(
                f'(pin {typ} line(at {xy(x, y)} {0 if side < 0 else 180})(length {length})(name "{PINS[kind][n - 1]}" {font(0.96)})(number "{n}" {font(0.9)}))'
            )
            coords[n] = (x, y, side)
    fields = (
        prop("Reference", "U", 0, h + 2, False)
        + prop("Value", kind, 0, -h - 2, False)
        + prop("Footprint", "")
        + prop("Datasheet", "")
    )
    hide = "(pin_numbers hide)" if simple else ""
    return (
        f'(symbol "{name}" (pin_names(offset 1)){hide}(exclude_from_sim no)(in_bom yes)(on_board yes){fields}(symbol "{kind}_1_1"'
        + "".join(lines)
        + "))",
        coords,
        h,
    )


# Draw each signal to its solder pad. Other harness pads are grouped by use.
DIRECT = {58: 1, 59: 2, 61: 3, 62: 4, 42: 6, 43: 7, 16: 16, 17: 17}
HARNESS = [[9, 10, 11, 12, 13], [19, 20, 14, 15], [21, 22, 23], [5, 8, 18]]
DIVIDER = {"R5": (238, 148), "R6": (292, 148), "C19": (292, 159)}


def grid(v):
    return round(v / 1.27) * 1.27


def location(ref):
    if ref.startswith("#"):
        return (55 + int(ref[-1]) * 28, 228)
    if ref[0] == "U":
        return [(66, 99), (163, 68.52), (163, 116), (163, 151)][int(ref[1]) - 1]
    if ref == "Y1":
        return (163, 185)
    i = int(ref[2:] if ref.startswith("TP") else ref[1:]) - 1
    if ref in DIVIDER:
        return DIVIDER[ref]
    if ref.startswith("TP"):
        for pin, pad in DIRECT.items():
            if i + 1 == pad:
                return (110, grid(99) + (MCU_RIGHT.index(pin) * 2 - 31) * 1.27)
        for col, group in enumerate(HARNESS):
            if i + 1 in group:
                return (238 + col * 47, 190 + group.index(i + 1) * 9)
        raise ValueError("Missing pad on drawing")
    if ref.startswith("H"):
        return (40 + 20 * i, 201)
    if ref.startswith("C"):
        if i > 18:
            i -= 1
        return (236 + (i % 4) * 46, 51 + (i // 4) * 10)
    if i > 5:
        i -= 2
    return (236 + (i % 4) * 46, 112 + (i // 4) * 12)


def draw(folder):
    symbols = {k: shape(k, "Pip:" + k) for k in PINS}
    items = []

    def note(msg, x, y, size=1.3):
        items.append(
            f"(text {q(msg)}(at {xy(x, y)} 0){font(size, justify='left bottom')}(uuid {uid(msg)}))"
        )

    def wire(tag, x, y, x2):
        items.append(
            f"(wire(pts(xy {xy(x, y)})(xy {xy(x2, y)}))(stroke(width 0)(type default))(uuid {uid(tag)}))"
        )

    def label(tag, net, x, y, side):
        items.append(
            f'(label "{net}"(at {xy(x, y)} {0 if side < 0 else 180}){font(1.0, justify=("left" if side < 0 else "right") + " bottom")}(uuid {uid(tag)}))'
        )

    for args in [
        ("Pip   /   Flight controller", 23, 22, 3.4),
        (
            "Follow the motion sample from U2 to U1. Four timer outputs command an external ESC.",
            23,
            32,
            1.65,
        ),
        ("01     Read the gyro", 29, 44, 1.9),
        ("02     Supply the logic", 132, 102, 1.9),
        ("03     Sample the cell", 132, 137, 1.9),
        ("04     Set the clock", 132, 172, 1.9),
        ("Bypass, clock and filter capacitors", 212, 42, 1.9),
        ("Reset, boot and motor bias", 212, 103, 1.9),
        ("Battery divider   /   PA0 reads half of the switched cell voltage", 212, 138, 1.6),
        ("Harness pads   /   TX and RX as seen by the processor", 212, 173, 1.9),
        ("Debug", 218, 182),
        ("Boost and sense", 265, 182),
        ("Eyes and radio", 312, 182),
        ("Signal returns", 359, 182),
        ("Motor order", 26, 159, 1.8),
        ("Viewed from above, nose forward", 26, 165),
        ("M4   Front left                     M2   Front right", 26, 174),
        ("M3   Rear left                      M1   Rear right", 26, 182),
        ("Mount holes   /   26 mm square, rotated 45 degrees", 26, 194, 1.4),
        ("External sources and common return", 26, 218, 1.4),
        (
            "TP19 takes regulated 5 V from the boost converter. TP14 only senses the cell through U4 and R5/R6.",
            26,
            247,
        ),
        ("To the ESC", 118, 76, 1.0),
        ("UART1   Radio", 118, 84, 1.0),
        ("UART2   Setup", 118, 89, 1.0),
        (
            "TP21 supplies the eyes. TP12 gives the probe its target voltage. Keep external power off both pads.",
            26,
            255,
        ),
        (
            "Cross TX and RX on both serial links. Use 3.3 V logic. Connect all returns. Keep motor current off this PCB.",
            26,
            263,
        ),
    ]:
        note(*args)
    # Draw the actual divider node. The two right-hand branches terminate at ground.
    middle = grid(263)
    a, b = grid(DIVIDER["R5"][0]) + 5.08, grid(DIVIDER["R6"][0]) - 5.08
    y, y2 = grid(DIVIDER["R5"][1]), grid(DIVIDER["C19"][1])
    wire("sense_a", a, y, middle)
    wire("sense_b", middle, y, b)
    wire("sense_c", middle, y2, b)
    items.append(
        f"(wire(pts(xy {xy(middle, y)})(xy {xy(middle, y2)}))(stroke(width 0)(type default))(uuid {uid('sense_d')}))"
    )
    items.append(
        f"(junction(at {xy(middle, y)})(diameter 0)(color 0 0 0 0)(uuid {uid('junction')}))"
    )
    label("battery", "VBAT_SENSE", middle, y, -1)
    parts = dict(PARTS)
    for i, net in enumerate([VIN, BAT, G], 1):
        parts[f"#FLG0{i}"] = {"kind": "FLAG", "value": net, "footprint": "", "nets": {1: net}}
    for ref, p in parts.items():
        k = p["kind"]
        _, coords, h = symbols[k]
        x, y = map(grid, location(ref))
        skip = k in {"PAD", "HOLE", "FLAG"}
        fields = prop("Reference", ref, x, y - h - 1.65, skip) + prop(
            "Value", p["value"], x, y + h + 1.65, skip
        )
        fields += prop("Footprint", p["footprint"], x, y) + prop(
            "Datasheet", p.get("source", ""), x, y
        )
        if p.get("mpn"):
            fields += prop("MPN", p["mpn"], x, y) + prop("Manufacturer", p["maker"], x, y)
        instances = (
            f'(instances(project "{NAME}"(path "/{uid("sheet")}" (reference "{ref}")(unit 1))))'
        )
        pins = "".join(f'(pin "{num}"(uuid {uid(ref + "." + str(num))}))' for num in coords)
        items.append(
            f'(symbol(lib_id "Pip:{k}")(at {xy(x, y)} 0)(unit 1)(exclude_from_sim no)(in_bom {"no" if skip else "yes"})(on_board {"no" if k == "FLAG" else "yes"})(dnp no)(uuid {uid(ref)}){fields}{pins}{instances})'
        )
        if skip and k != "FLAG":
            note(ref, x + 2.2, y + 0.7, 1.0)
        for n, (dx, dy, side) in coords.items():
            px, py = x + dx, y - dy
            tag = ref + "." + str(n)
            net = p["nets"].get(n)
            if not net:
                if TYPES.get(k, {}).get(n) != "no_connect":
                    items.append(f"(no_connect(at {xy(px, py)})(uuid {uid('nc' + tag)}))")
                continue
            if (ref, n) in {("R5", 2), ("R6", 1), ("C19", 1)}:
                continue
            if k == "PAD" and int(ref[2:]) in DIRECT.values():
                continue
            if k == "IMU" and side < 0:
                # These pins share actual wires with the first five active MCU pins.
                continue
            if k == "MCU" and (n in MCU_RIGHT[:5] or n in DIRECT):
                end = grid(location("U2")[0]) - 15.24 if n not in DIRECT else grid(110) - 5.08
                wire("wire" + tag, px, py, end)
                label("label" + tag, net, px, py, -1)
            else:
                end = px + 2.54 * side
                wire("wire" + tag, px, py, end)
                label("label" + tag, net, end, py, -side)
    defs = "".join(s[0] for s in symbols.values())
    body = "\n".join(items)
    (folder / (NAME + ".kicad_sch")).write_text(
        f'(kicad_sch(version 20250114)(generator "pip")(uuid {uid("sheet")})(paper "A3")(title_block(title "Pip flight controller")(rev "A"))(lib_symbols {defs})\n{body}\n(sheet_instances(path "/"(page "1")))(embedded_fonts no))\n'
    )
    (folder / "Pip.kicad_sym").write_text(
        "(kicad_symbol_lib(version 20241209)(generator kicad_symbol_editor)"
        + "".join(shape(k, k)[0] for k in PINS)
        + ")\n"
    )
    for table, ext in [("sym", "kicad_sym"), ("fp", "pretty")]:
        (folder / f"{table}-lib-table").write_text(
            f'({table}_lib_table(version 7)(lib(name "Pip")(type "KiCad")(uri "${{KIPRJMOD}}/Pip.{ext}")(options "")(descr "")))\n'
        )
    rules = {
        "min_clearance": 0.15,
        "min_track_width": 0.15,
        "min_through_hole_diameter": 0.3,
        "min_via_diameter": 0.65,
        "copper_edge_clearance": 0.3,
        "min_via_annular_width": 0.15,
    }
    default = {
        "name": "Default",
        "clearance": 0.15,
        "track_width": 0.18,
        "via_diameter": 0.65,
        "via_drill": 0.3,
    }
    (folder / (NAME + ".kicad_pro")).write_text(
        json.dumps(
            {
                "board": {"design_settings": {"rules": rules}},
                "net_settings": {"meta": {"version": 3}, "classes": [default]},
            },
            indent=2,
        )
        + "\n"
    )
