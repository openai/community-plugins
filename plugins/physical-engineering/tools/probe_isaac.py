#!/usr/bin/env python3
"""Check one native PhysX step and, optionally, two RTX frames in Isaac Sim 6.2."""
import argparse
import json
from pathlib import Path
import platform
import sys
import traceback

DT = 0.001
ATOL = 1e-5


def physics(report):
    import numpy as np
    from isaacsim.core.experimental.prims import RigidPrim
    from isaacsim.core.experimental.utils import app, stage
    from isaacsim.core.simulation_manager import SimulationManager as sim
    from isaacsim.core.version import get_version
    from pxr import Gf, PhysxSchema, UsdGeom, UsdPhysics

    version = get_version()
    report.update(version=version[0], build=version[-1], backend=sim.get_active_physics_engine())
    if not version[0] or report["backend"] != "physx":
        raise RuntimeError("Expected an identified Isaac Sim build with PhysX active")

    scene = stage.create_new_stage()
    UsdGeom.SetStageMetersPerUnit(scene, 1.0)
    UsdGeom.SetStageUpAxis(scene, UsdGeom.Tokens.z)
    sim.setup_simulation(dt=DT, device="cpu")
    (physics_scene,) = sim.get_physics_scenes()
    physics_scene.set_gravity([0, 0, 0])

    root = UsdGeom.Xform.Define(scene, "/Probe").GetPrim()
    body = RigidPrim("/Probe", reset_xform_op_properties=True)
    rigid = PhysxSchema.PhysxRigidBodyAPI(root)
    rigid.CreateLinearDampingAttr(0.0)
    rigid.CreateAngularDampingAttr(0.0)
    mass = UsdPhysics.MassAPI.Apply(root)
    mass.CreateMassAttr(0.2)
    mass.CreateCenterOfMassAttr(Gf.Vec3f(0.02, 0, 0))
    mass.CreateDiagonalInertiaAttr(Gf.Vec3f(0.001, 0.002, 0.0025))
    mass.CreatePrincipalAxesAttr(Gf.Quatf(1.0))
    cube = UsdGeom.Cube.Define(scene, "/Probe/Cube")
    cube.CreateSizeAttr(0.1)
    cube.CreateDisplayColorAttr([(0.01, 0.02, 0.8)])
    UsdPhysics.CollisionAPI.Apply(cube.GetPrim())

    app.play()
    sim.initialize_physics()
    if not body.is_physics_tensor_entity_valid():
        raise RuntimeError("PhysX did not initialize the rigid body")
    inertia = body.get_inertias().numpy().reshape(3, 3)
    report.update(mass_kg=body.get_masses().numpy().item(),
                  com_m=body.get_coms()[0].numpy()[0].tolist(),
                  inertia_kg_m2=np.diag(inertia).tolist(),
                  observed_dt_s=sim.get_physics_dt())
    np.testing.assert_allclose(report["mass_kg"], 0.2, atol=1e-7)
    np.testing.assert_allclose(report["com_m"], [0.02, 0, 0], atol=1e-7)
    np.testing.assert_allclose(inertia, np.diag([0.001, 0.002, 0.0025]), atol=1e-7)
    np.testing.assert_allclose(report["observed_dt_s"], DT, atol=1e-8)

    for x, wy in [(0.07, -0.025), (0.02, 0.0)]:
        body.set_world_poses(positions=[0, 0, 0], orientations=[1, 0, 0, 0])
        body.set_velocities(linear_velocities=[0, 0, 0], angular_velocities=[0, 0, 0])
        start = sim.get_simulation_time()
        # PhysX applies the moment arm. Do not add the same torque a second time.
        body.apply_forces_and_torques_at_pos(forces=[0, 0, 1], positions=[x, 0, 0], local_frame=False)
        sim.step()
        elapsed = sim.get_simulation_time() - start
        v, w = (a.numpy()[0] for a in body.get_velocities())
        if not np.isfinite([*v, *w, elapsed]).all():
            raise ValueError("Nonfinite native state")
        case = dict(point_x_m=x, elapsed_s=elapsed, v_com_m_s=v.tolist(), omega_rad_s=w.tolist(),
                    expected_v_com_m_s=[0, 0, 0.005], expected_omega_rad_s=[0, wy, 0])
        report["cases"].append(case)
        np.testing.assert_allclose(elapsed, DT, atol=1e-8)
        np.testing.assert_allclose(v, case["expected_v_com_m_s"], rtol=0, atol=ATOL)
        np.testing.assert_allclose(w, case["expected_omega_rad_s"], rtol=0, atol=ATOL)
    return body, scene


def camera(out, body, scene, frames):
    import numpy as np
    from PIL import Image
    from isaacsim.core.rendering_manager import RenderingManager
    from isaacsim.core.simulation_manager import SimulationManager as sim
    from isaacsim.sensors.experimental.rtx import CameraSensor, RtxCamera
    from pxr import UsdGeom, UsdLux

    # The camera looks down -Z. The red marker at +Y should appear above center.
    marker = UsdGeom.Sphere.Define(scene, "/Probe/Marker")
    marker.CreateRadiusAttr(0.025)
    marker.AddTranslateOp().Set((0, 0.06, 0.06))
    marker.CreateDisplayColorAttr([(1.0, 0.001, 0.001)])
    UsdLux.DomeLight.Define(scene, "/Light").CreateIntensityAttr(1000.0)
    cam = RtxCamera("/Camera", translations=[0, 0, 1], orientations=[1, 0, 0, 0], tick_rate=0.0)
    # Isaac Sim 6.2 converts this value to tenths of a stage unit in USD.
    # A focal length of 24 against the 20.955 aperture keeps both poses in view.
    cam.camera.set_focal_lengths(2.4)
    cam.camera.set_clipping_ranges(0.01, 10.0)
    sensor = CameraSensor(cam, resolution=(256, 256), annotators=["rgb"])

    body.set_world_poses(positions=[-0.12, 0, 0], orientations=[1, 0, 0, 0])
    body.set_velocities(linear_velocities=[1, 0, 0], angular_velocities=[0, 0, 0])
    start = sim.get_simulation_time()
    for i, steps in enumerate((1, 240)):
        sim.step(steps=steps, update_fabric=sim.is_fabric_enabled())
        t = sim.get_simulation_time()
        x = float(body.get_world_poses()[0].numpy()[0, 0])
        np.testing.assert_allclose(t - start, (1 + 240 * i) * DT, atol=1e-6)
        np.testing.assert_allclose(x, -0.12 + (t - start), atol=1e-4)
        # Let the renderer catch up at a fixed physics time. Only accept the expected side.
        for _ in range(60):
            RenderingManager.render()
            image, _ = sensor.get_data("rgb")
            if image is None:
                continue
            rgb = image.numpy()[:, :, :3].copy()
            r, g, b = rgb.astype(float).transpose(2, 0, 1)
            rows, cols = np.where((r > 50) & (r > 1.5 * np.maximum(g, b)))
            if len(rows) >= 20 and rows.mean() < 123 and (cols.mean() - 128) * x > 1:
                break
        else:
            raise RuntimeError("Missing, stale or incorrectly oriented RTX marker")
        np.testing.assert_allclose(sim.get_simulation_time(), t, atol=1e-8)
        name = f"frame-{i}.png"
        Image.fromarray(rgb).save(out / name)
        frames.append(dict(path=name, time_s=t, body_x_m=x, marker_px=[float(cols.mean()), float(rows.mean())]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path, help="Fresh directory for result.json and optional frames")
    parser.add_argument("--camera", action="store_true", help="Also verify two timestamped RTX images")
    args = parser.parse_args()
    out = args.out.absolute()
    try:
        out.mkdir(parents=True, exist_ok=False)
    except OSError as exc:
        print(f"Isaac Sim probe could not create the output folder: {exc}", file=sys.stderr)
        return 1

    sys.argv = sys.argv[:1]  # Keep this diagnostic's options out of Kit's command line.
    report = dict(engine="isaac-sim", host=platform.platform(aliased=True), python=platform.python_version(), dt_s=DT,
                  atol=ATOL, cases=[], status="failed", physics_status="failed")
    application = None
    code = 1
    try:
        from isaacsim import SimulationApp

        application = SimulationApp({"headless": True})
        body, scene = physics(report)
        report["physics_status"] = "passed"
        if args.camera:
            report["camera"] = dict(status="failed", frames=[])
            # Preserve the physics evidence even if the renderer hangs or aborts Kit.
            (out / "result.json").write_text(json.dumps(report, allow_nan=False, indent=2) + "\n", encoding="utf-8")
            camera(out, body, scene, report["camera"]["frames"])
            report["camera"]["status"] = "passed"
        report["status"] = "passed"
        code = 0
    except Exception as exc:
        report["error"] = f"{type(exc).__name__}: {exc}"
        traceback.print_exc()
    finally:
        try:
            (out / "result.json").write_text(json.dumps(report, allow_nan=False, indent=2) + "\n", encoding="utf-8")
        finally:
            if application is not None:
                application.close(exit_code=code)
    return code


if __name__ == "__main__":
    sys.exit(main())
