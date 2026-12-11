# Check Isaac Sim on an RTX workstation

**Tested on Brev** with the NVIDIA Isaac Sim 6.2.0 Linux container (build `release.52805.02189a84.gl`), one RTX A6000 and driver 595.91.07. CPU PhysX passed both force cases. The RTX camera observed the marker move from about (90, 109) to (166, 109) pixels in 0.240 s. This checks a known scene on one configuration. Verify each project separately.

## Choose the host

Use an existing installation on an authorized workstation or cloud instance. Check the [GPU, driver, operating system and compatibility checker](https://docs.isaacsim.omniverse.nvidia.com/6.2.0/installation/requirements.html) for that release. RTX rendering needs a supported GPU with ray tracing hardware. On a Mac, prepare the [transfer](../simulation.md#transfer-and-return) locally. Provisioning a machine and uploading files are separate decisions.

Use the [standalone launcher](https://docs.isaacsim.omniverse.nvidia.com/6.2.0/python_scripting/manual_standalone_python.html) that comes with the target build or its configured Python environment. Check the vendor's standalone example first. Record the installation method, actual build, GPU and driver. Keep the CAD interpreter separate.

## Run the diagnostic

On Linux, set `PE_PLUGIN` to the installed plugin directory on the host and `PE_ISAAC_PYTHON` to the absolute path of its Isaac launcher, for example `python.sh`. Run in a writable directory. Use a fresh folder for each attempt. The timeout bounds Kit startup and shutdown as well as the experiment.

```sh
run="$(mktemp -d)" || exit 1
printf 'Results in %s\n' "$run"
nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv > "$run/gpu.csv"
probe="$PE_PLUGIN/tools/probe_isaac.py"
timeout -k 30s 600s "$PE_ISAAC_PYTHON" "$probe" --out "$run/physics" > "$run/physics.log" 2>&1 &&
timeout -k 30s 600s "$PE_ISAAC_PYTHON" "$probe" --camera --out "$run/camera" > "$run/camera.log" 2>&1
```

Check both process exits and each fresh `result.json`. Keep the logs on failure. A timeout, missing dependency, missing result or unexpected backend leaves the corresponding check open.

- **Physics.** The [probe](../../tools/probe_isaac.py) uses CPU PhysX with a free 0.2 kg body, no gravity or damping, and a center of mass at X = 0.02 m. A 1 N force along world +Z at X = 0.07 m for 1 ms should yield +0.005 m/s at the center and −0.025 rad/s around Y. Repeating at X = 0.02 m should keep the translation and eliminate rotation. Check all components within 0.00001 in the stated units. Verify the loaded placement, mass, inertia and elapsed physics time before investigating the force.
- **Camera.** The second invocation repeats physics and adds an overhead [RTX camera](https://docs.isaacsim.omniverse.nvidia.com/6.2.0/sensors/isaacsim_sensors_camera.html). Inspect both PNGs. The red marker should stay above center and travel from left to right. Check frame times and body positions in the report. Rendering waits at each sampled physics pose. A failed camera check leaves numerical evidence separate under `physics_status`. If the frames contain only a background, check the field of view. The 6.2 experimental setter multiplies focal length by ten when writing USD. The probe sets 2.4 to produce a focal length of 24 against a 20.955 aperture. Also check the camera axes, exposure and annotator output.

## Return a project run

Keep the editable model and entry point in the project. Start `SimulationApp` before importing Kit extensions. Reopen the relocated stage and resolve layer, texture, mesh and script dependencies. Check metres per unit, up axis, an asymmetric datum, collision shapes and the loaded inertial frame. A convex collision mesh can close an opening in a visual part.

Use the [native stepping and rendering APIs](https://docs.isaacsim.omniverse.nvidia.com/6.2.0/migration_guides/isaac_sim_6_0/core_api_to_core_experimental.html). Drive each step with current simulator state and record inputs, poses, contacts and time. Apply a force at its physical point once. A separately supplied moment about the center must exclude any lever arm already applied by the solver. Sample images at named events and check timestamps against the state trace. Close the app even after failure.

Return the selected input digests, exact command and environment, raw trace, logs, reviewed images, assumptions and measured decision. [Recheck the handoff](../handoffs.md) against the current sources. A successful runtime check alone cannot establish the project requirement.
