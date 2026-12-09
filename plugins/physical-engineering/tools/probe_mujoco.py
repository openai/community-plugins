#!/usr/bin/env python3
"""Exercise a native MuJoCo step with a known force and an offset center of mass."""
import argparse
import json
import math
from pathlib import Path
import platform
import sys

DT = 0.001
ATOL = 1e-5
MODEL = """<mujoco>
  <option timestep="0.001" gravity="0 0 0"/>
  <worldbody>
    <body name="sample">
      <freejoint/>
      <inertial pos="0.02 0 0" mass="0.2" diaginertia="0.001 0.002 0.0025"/>
    </body>
  </worldbody>
</mujoco>"""


def measure(mj, model, body, point_x):
    data = mj.MjData(model)
    mj.mj_forward(model, data)
    # At rest the body and world axes coincide. Apply the load once, in world SI.
    mj.mj_applyFT(model, data, [0, 0, 1.], [0, 0, 0], [point_x, 0, 0], body.id, data.qfrc_applied)
    mj.mj_step(model, data)
    mj.mj_forward(model, data)
    # This body has no children. Its subtree velocity is the mass-center velocity,
    # which differs from the velocity of the free joint's displaced origin.
    mj.mj_subtreeVel(model, data)
    return {
        "point_x_m": point_x,
        "elapsed_s": data.time,
        "v_com_m_s": data.subtree_linvel[body.id].tolist(),
        "omega_rad_s": data.qvel[3:].tolist(),  # local Y is also world Y for this rotation
        "expected_v_com_m_s": [0, 0, DT / 0.2],
        "expected_omega_rad_s": [0, -(point_x - 0.02) * DT / 0.002, 0],
    }


def matches(actual, expected, tolerance):
    return all(math.isclose(a, b, rel_tol=0, abs_tol=tolerance)
               for a, b in zip(actual, expected, strict=True))


def run(out):
    import mujoco as mj

    (out / "sample.xml").write_text(MODEL, encoding="utf-8")
    model = mj.MjModel.from_xml_string(MODEL)
    body = model.body("sample")
    cases = [measure(mj, model, body, x) for x in (0.07, 0.02)]
    mass = float(model.body_mass[body.id])
    properties_ok = (math.isclose(mass, 0.2) and math.isclose(model.opt.timestep, DT)
                     and matches(body.ipos, [0.02, 0, 0], 1e-7)
                     and matches(body.inertia, [0.001, 0.002, 0.0025], 1e-7))
    motion_ok = all(
        math.isclose(case["elapsed_s"], DT)
        and matches(case["v_com_m_s"], case["expected_v_com_m_s"], ATOL)
        and matches(case["omega_rad_s"], case["expected_omega_rad_s"], ATOL)
        for case in cases
    )
    return dict(version=mj.__version__, build=mj.mj_versionString(), observed_dt_s=model.opt.timestep,
                mass_kg=mass, com_m=body.ipos.tolist(), inertia_kg_m2=body.inertia.tolist(),
                cases=cases, status="passed" if properties_ok and motion_ok else "failed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path, help="Fresh directory for XML and result.json")
    out = parser.parse_args().out
    try:
        out.mkdir(parents=True, exist_ok=False)
        result = dict(engine="mujoco", python=platform.python_version(), host=platform.platform(aliased=True),
                      dt_s=DT, atol=ATOL, status="failed")
        try:
            result.update(run(out))
            payload = json.dumps(result, indent=2, allow_nan=False)
        except (ImportError, OSError, RuntimeError, TypeError, ValueError) as exc:
            result = dict(engine="mujoco", status="failed", error=f"{type(exc).__name__}: {exc}")
            payload = json.dumps(result, indent=2)
        (out / "result.json").write_text(payload + "\n", encoding="utf-8")
    except OSError as exc:
        print(f"MuJoCo probe could not complete: {exc}", file=sys.stderr)
        return 1
    print(payload)
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
