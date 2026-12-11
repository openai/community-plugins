# Reproduce the Pip illustrations

First [build Pip](../../../../plugins/physical-engineering/references/pip/README.md) with KiCad and the CAD runtime. Set `PIP` to the resulting directory containing `board/` and `model/`. Run these optional commands from this directory. The plugin builds its own interactive viewer. These extra tools are only for the documentation images.

- [Board plot](board.md) uses KiCad's own layer export with a contrasting palette.
- [Clearance drawing](clearance.py) projects the exported solids from above. The red patch is the saved three-dimensional intersection at 36°. The dots mark projected endpoints of measured distances. Inspect the reports for the actual 3D values.
- [Controller image](../../../../plugins/physical-engineering/assets/pip-fc.png) is a top render from the finished KiCad project. Use the same stock 3D library as the board export.
- [Controller entry](entry.py) cuts the exported frame, board and interference solid along the diagonal between two opposite motors. The arrows show the direction of insertion.
- [Assembly render](render_pip.py) reads the same GLB as the interactive viewer. It adds lighting, finishes, an illustrative LED glow and a ground plane. The first run with uv downloads a separate rendering environment. Use `--draft` for a quick preview.

```sh
"$PE_RUNTIME/bin/python" -B clearance.py "$PIP/model" pip-clearance.svg
"$PE_KICAD_CLI" pcb render --side top --width 1400 --height 1400 --quality high -o pip-fc.png "$PIP/fc/project/pip-fc.kicad_pcb"
"$PE_RUNTIME/bin/python" -B entry.py "$PIP/model" pip-entry.svg
uv run render_pip.py "$PIP/model/assembly.glb" pip.png
```

Check the figures against the board revision, poses and measured gaps before updating the [plugin assets](../../../../plugins/physical-engineering/assets). Keep generated build outputs outside the plugin.
