# Check a MuJoCo experiment

Use MuJoCo for questions about motion, contact and control. For a fixed part gap, start with [CAD measurements](../fit.md). For supplied experiments, preserve the original environment and native model before making changes.

## Check the Python environment

Use the project's interpreter if it already has MuJoCo. Otherwise the following creates a separate CPU environment in the current workspace with [uv](https://docs.astral.sh/uv/). It downloads packages and, if needed, Python. Leave the CAD environment unchanged. Set `PE_PLUGIN` to the [installed root](../compatibility.md#install-from-the-command-line).

```sh
uv venv --python 3.12 .venv-mujoco
export PE_MUJOCO_PYTHON="$PWD/.venv-mujoco/bin/python"
uv pip install --python "$PE_MUJOCO_PYTHON" 'mujoco==3.8.0' 'numpy==2.2.1'
```

Choose a fresh output directory. The diagnostic runs headless with no project inputs.

```sh
"$PE_MUJOCO_PYTHON" "$PE_PLUGIN/tools/probe_mujoco.py" --out check-mujoco
cat check-mujoco/result.json
```

Check both the exit code and `status`. From rest, a 1 N upward force for 1 ms gives the 0.2 kg body's center a velocity of 0.005 m/s. Applied 50 mm to the right of that center it also produces −0.025 rad/s about Y. Applied at the center it produces zero rotation. Each case starts from rest. The report includes the loaded mass, center, inertia and measured time. The resolution is specific to this check.

- On an import error, check the exact interpreter and wheel architecture. On macOS keep the usual system directories including `/usr/sbin` on PATH for `sysctl`. An interactive passive viewer may need `mjpython`. The probe needs neither a viewer nor a GPU.
- On a numerical mismatch, inspect the loaded frame, time step, damping and force application point. A force at a point includes its own moment. Measure center velocity separately from velocity at an offset body origin.

## Run the project

1. Keep the editable MJCF, assets, model generator and control loop together. Resolve paths relative to the model. Record which assembly occurrences move, their mass sources, constraints and collision simplifications. Use consistent units. Confirm an asymmetric location and compare the compiled body properties to the installed design.
2. Start with a known load or unforced motion. Log native simulation time, state, commands and relevant interactions. Reset for each trial. Clear transient applied forces each step. Keep a fixed integration interval independent of any frame capture. Opening an XML file alone does not reproduce a Python feedback loop.
3. For the [connector opening](../indicator-enclosure.md), model the material around the aperture with separate collision shapes. A convex hull across it can block the plug. Test a known blocked pose and a clear one. Check actual travel and contact pairs, reduce the time step and corroborate small gaps independently against reimported STEP. Record any disagreement.
4. [Return the result](../simulation.md) with the exact launch command, dependency versions, raw measurements and independent check. Preserve the failed case. A solver that starts successfully can still represent the wrong design.

See the [MuJoCo Python bindings](https://mujoco.readthedocs.io/en/3.8.0/python.html) and [simulation loop](https://mujoco.readthedocs.io/en/3.8.0/programming/simulation.html).
