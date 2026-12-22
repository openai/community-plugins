# /// script
# requires-python = ">=3.11,<3.12"
# dependencies = [
#   "mitsuba==3.9.1", "trimesh==5.2.2", "numpy==1.26.4",
#   "scipy==1.17.1", "opencv-python-headless==4.11.0.86",
# ]
# ///
"""Render the README illustration from Pip’s assembled GLB with a CPU path tracer.

Build the example with references/pip/build.py. From this directory, run
`uv run render_pip.py path/to/assembly.glb pip.png`. Add `--draft` for a quick
preview. Only the renderer needs these dependencies. Inspect the image before
replacing plugins/physical-engineering/assets/pip.png.

The GLB supplies every part and pose, including the smile artwork and the
installed flight controller and modeled peripherals. The finishes and LED glow illustrate
the design. Use the STEP checks for dimensions.
"""

import argparse
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

import cv2
import mitsuba as mi
import numpy as np
import trimesh

mi.set_variant("scalar_rgb")
T = mi.ScalarTransform4f


def rgb(value):
    return {"type": "rgb", "value": list(value)}


def light(position, size, power):
    aim = T().look_at(origin=position, target=[0, 8, 0], up=[0, 1, 0])
    return {
        "type": "rectangle",
        "to_world": aim @ T().scale([*size, 1]),
        "emitter": {"type": "area", "radiance": rgb(power)},
    }


def studio(draft):
    return {
        "type": "scene",
        "integrator": {"type": "path", "max_depth": 4},
        "sensor": {
            "type": "perspective",
            "fov": 23.25,
            "fov_axis": "x",
            "to_world": T().look_at(origin=[51, 111, 243], target=[-2, -1, 0], up=[0, 1, 0]),
            "film": {
                "type": "hdrfilm",
                "width": 768 if draft else 1536,
                "height": 500 if draft else 1000,
                "rfilter": {"type": "gaussian"},
            },
            "sampler": {"type": "independent", "sample_count": 64 if draft else 768},
        },
        "ground": {
            "type": "rectangle",
            "to_world": T().translate([0, -20, 0]) @ T().rotate([1, 0, 0], -90) @ T().scale(10000),
            "bsdf": {"type": "diffuse", "reflectance": rgb([0.99, 0.91, 0.79])},
        },
        "sky": {"type": "constant", "radiance": rgb([0.16, 0.19, 0.25])},
        "key": light([-124, 144, 40], [47, 63], [11.1, 10.25, 9.4]),
        "rim": light([110, 113, -124], [49, 23], [13.8, 14.4, 15.7]),
        "fill": light([95, 60, 104], [14, 66], [3.2, 3.3, 3.8]),
        "strip": light([-148, 40, -30], [5, 57], [6, 6, 6]),
    }


def finishes(name, part):
    """Assign optical finishes to existing faces. GLB uses Y up and +Z forward."""
    color = tuple(part.visual.material.baseColorFactor[:3] / 255)
    if "LED_D3" in name:
        # KiCad’s stock 3 mm LED has separate surfaces for leads, barrel and
        # dome. Use brighter facets toward the tip to suggest the lit lens.
        width, height, depth = part.extents
        if max(width, height) < 0.6:
            yield part, ((0.67, 0.66, 0.63), 0.23, 0.8, None)
        elif not np.allclose((width, height, depth), (3, 3, 1.5), atol=0.02):
            yield part, ((1, 0.25, 0.003), 0.19, 0, (0.25, 0.036, 0.001))
        else:
            low, high = part.bounds[:, 2]
            bands = (14 * (part.triangles_center[:, 2] - low) / (high - low)).astype(int)
            for band in np.unique(bands):
                faces = part.submesh([np.flatnonzero(bands == band)], append=True)
                t = ((band + 0.5) / 14) ** 4
                glow = (1 + 7 * t, 0.13 + 2.6 * t, 0.002 + 0.36 * t**2)
                yield faces, ((1, 0.17, 0.003), 0.15, 0, glow)
    elif "R_0603" in name:
        yield part, ((0.45, 0.41, 0.38), 0.22, 0.63, None)
    elif name.startswith(("windings", "shaft", "bell")):
        yield part, (tuple(np.clip(np.array(color) * 1.65, 0, 1)), 0.22, 0.6, None)
    else:
        palette = {
            "frame": (0.013, 0.345, 0.282),
            "saddle": (0.013, 0.345, 0.282),
            "hood": (1, 0.18, 0.027),
            "prop": (1, 0.77, 0.48),
            "smile": (1, 1, 0.93),
        }
        yield part, (palette.get(name.split("_")[0], color), 0.32, 0, None)


def render(source, draft):
    model = trimesh.load_scene(source)
    groups = defaultdict(list)
    for name in model.graph.nodes_geometry:
        pose, key = model.graph[name]
        part = model.geometry[key].copy().apply_transform(pose).apply_scale(1000)
        for surface, finish in finishes(name, part):
            groups[finish].append(surface)

    scene = studio(draft)
    with TemporaryDirectory() as tmp:
        for i, ((color, roughness, metal, glow), parts) in enumerate(groups.items()):
            path = Path(tmp) / f"{i}.ply"
            trimesh.util.concatenate(parts).export(path, vertex_normal=True)
            shape = {
                "type": "ply",
                "filename": str(path),
                "bsdf": {
                    "type": "principled",
                    "base_color": rgb(color),
                    "roughness": roughness,
                    "metallic": metal,
                },
            }
            if glow:
                shape["emitter"] = {"type": "area", "sampling_weight": 0.005, "radiance": rgb(glow)}
            scene[f"part{i}"] = shape
        return np.array(mi.render(mi.load_dict(scene), seed=0))


def develop(image):
    def blur(x, radius):
        return cv2.GaussianBlur(x, (0, 0), radius)

    bloom = np.clip(image - 1.4, 0, 7)
    image += 0.12 * blur(bloom, len(image) * 0.012) + 0.07 * blur(bloom, len(image) * 0.032)
    x = image * 1.14
    x = np.where(x < 0.55, x, 0.55 + 0.45 * (1 - np.exp(-(x - 0.55) / 0.45)))
    x = np.maximum(x - 0.0025, 0) ** 0.47
    x = cv2.bilateralFilter(x, 9, 0.095, 3)
    x = cv2.bilateralFilter(x, 17, 0.03, 5)
    x += 0.19 * (x - blur(x, 1.15))
    return np.uint8(np.clip(x, 0, 1) * 255 + 0.5)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("assembly", type=Path)
    parser.add_argument("png", type=Path)
    parser.add_argument("--draft", action="store_true")
    args = parser.parse_args()
    pixels = develop(render(args.assembly, args.draft))
    if not cv2.imwrite(str(args.png), pixels[:, :, ::-1], [cv2.IMWRITE_PNG_COMPRESSION, 9]):
        raise OSError(f"Could not write {args.png}")
