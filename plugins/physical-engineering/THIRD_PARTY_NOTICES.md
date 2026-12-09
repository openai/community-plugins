# Third-party notices

Unless marked otherwise, the original Physical Engineering scripts, fixtures,
skills, icon and documentation use the Apache-2.0 license in LICENSE.

## Optional simulation runtimes

The diagnostics use separately installed MuJoCo or NVIDIA Isaac Sim and
their dependencies. These runtimes and their assets are not distributed
with the plugin. Review the applicable vendor terms before use or transfer.

## KiCad

Native electronics commands use a separately installed [KiCad](https://www.kicad.org/)
CLI and optionally its Python bindings. KiCad and its component libraries have
their own licenses. The plugin does not distribute them. Check licensing for
the symbols, footprints and models you include in a design handoff.

The [Pip illustrations](references/pip/README.md) show an original layout
using symbols, footprints and component geometry from the KiCad 9.0.2
stock libraries. Credit to the KiCad library contributors. See the
[KiCad library license and design exception](https://www.kicad.org/libraries/license/).
The example reads the libraries from your KiCad installation.

## Pip flight controller and firmware

The Pip design adapts the processor interface, motion sensor footprint and mounting outline of Tony Loehr’s Apache-2.0 Lantern F405 example. The new circuit, placement and routes are described in the [controller notes](references/pip/controller/README.md).

The Pip target header `config.h` uses [GPL-3.0-or-later](references/pip/controller/firmware/COPYING). The optional [firmware build](references/pip/controller/firmware/README.md) uses Betaflight under its GNU General Public License. The plugin contains the target configuration and build tools. It fetches upstream source only when you explicitly run that build without a local archive. Keep the matching source, configuration and license with any firmware you distribute.

## Text-to-CAD

This package integrates with separately installed Text-to-CAD 0.10.3:
https://github.com/earthtojake/text-to-cad

The assembly-placement traversal follows the public inspection example in
`skills/cad/references/inspection-and-validation.md` at upstream commit
`4d42cb0bd9a61b46254bc8cf9bd9ae1f45c3295b`. Adaptations serve the plugin's
independent geometry verifier. Upstream is not represented as the author or
maintainer of this plugin. Its packages are not embedded in the plugin.

MIT License

Copyright (c) 2026 Thompson Labs LLC

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

## Runtime dependencies

The separate runtime installs the versions in `scripts/requirements.txt`.
Their own distribution licenses remain in that runtime. This package does not
relicense build123d, Open CASCADE/OCP, NumPy, matplotlib, materials libraries or
other installed dependencies. Record resolved versions in the evidence bundle;
review their license terms before redistributing a bundled Python runtime.

The earlier Whoop 65 fixture uses original synthetic envelopes and generic purchased-item
descriptions. It contains no vendor CAD or customer data.
