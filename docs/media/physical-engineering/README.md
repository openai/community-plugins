# Physical Engineering examples and recordings

Use Codex to design a board in KiCad, fit it into a mechanical assembly and check revisions against the same dimensions. The [plugin guide](../../../plugins/physical-engineering/README.md) covers setup. The [exchange guide](../../../plugins/physical-engineering/references/tool-exchange.md) explains what to bring from another editor.

## Lantern 65 Studio

[![The December 7 Lantern 65 Studio assembly](../../../plugins/physical-engineering/assets/lantern-65-studio.jpg)](lantern-65-studio/README.md)

[Start the Studio project](lantern-65-studio/README.md) or [watch the flight](lantern-65-studio/README.md#four-rings-and-a-roll). You can change both acceptance limits without a GPU.

| Phase | Try it | Bring to the next review |
| --- | --- | --- |
| CAD | [Measure three outlines](lantern-65-studio/fit/README.md) | An interference solid and the frame gaps at the same mounting locations |
| PCB | [Trace U2 and M4](lantern-65-studio/README.md#hand-the-result-to-electrical) | A parts count for five boards and a signal mapped to a physical corner |
| Simulation | [Compare the native views and recovery curves](lantern-65-studio/README.md#change-the-recovery-requirement) | A decision at 0.90 s and the first sample that passes |
| Revision | [Return the decision to design](lantern-65-studio/README.md#return-the-decision-to-design) | Which results still apply and what needs another run |

Looking for the November film, offline tour or original editable design kit? They are in the [earlier workshop](lantern-65/README.md). Its 26-placement controller and frame are a separate design.

## Build Pip in Codex

For a shorter hands-on example, [build Pip](../../../plugins/physical-engineering/references/pip/README.md) or use the [live prompts](../../physical-engineering-demo-runbook.md). Trace a motor signal, install the board from below and turn the blade beside the LED eyes. Pip has its own optional [Betaflight target](../../../plugins/physical-engineering/references/pip/controller/firmware/README.md).

## Other exercises

| Question | What to open |
| --- | --- |
| Can we accept the thicker display? | [Handheld walkthrough](../../../plugins/physical-engineering/references/imported-assembly.md). Compare a part record and STEP, measure the stack and repeat the check on rebuild. |
| What happens if the board moves up 0.50 mm? | [Plant monitor live prompts](../../physical-engineering-enclosure-runbook.md). Open the exploded enclosure, inspect the two gaps and follow the board into the workbook. |
| Does the battery estimate still apply? | [Analysis example](../../../plugins/physical-engineering/references/tool-exchange.md). Change the sampling input and see which saved result needs attention. |
| Can I start with another editor? | [Independent STEP files](../../../plugins/physical-engineering/references/step-examples.md) from FreeCAD, Onshape and an Altium project. Inspect and measure them locally. |
| Can I start with an empty project? | [Author a two-part gauge](../../../plugins/physical-engineering/references/new-assembly.md) or [wire and route a KiCad indicator](../../../plugins/physical-engineering/references/new-board/README.md). |

## Recorded examples

- [Guard and sensor test bench](guard-bench/README.md). Inspect the fixture,
  recorder design and sourcing records for a proposed physical experiment.
- [Earlier flight controller study](whoop-flight-controller/README.md).
  Download its own revision and read-along.

The [rebuild reports](../../physical-engineering-assembly-rebuilds.md)
preserve measured results for the enclosure and a separate reference aircraft.
All recordings and kits are optional. Use their recorded revisions for replay.

## Battery tray animation

[![Build from a brief in Codex](poster.png)](physical-engineering-from-brief.mp4)

**[Watch the two-minute demo](physical-engineering-from-brief.mp4)** ·
[Captions: SRT](physical-engineering-from-brief.srt) ·
[Captions: VTT](physical-engineering-from-brief.vtt) ·
[Repeat the tray exercise](../../physical-engineering-battery-tray-runbook.md)

Build a battery tray and removable electronics bridge from a brief. Check the
fit, introduce a wider battery, preserve the failure, then revise the design
and deliver checked CAD.

### Source and review

This narrated animation uses actual CAD construction stages, sections and
separately rebuilt geometry. It introduces the live exercise; it is not a
continuous screen recording. The video bytes are unchanged from the reviewed
delivery. The poster is its unaltered frame at 115 seconds.

The [manifest](manifest.json) records file hashes, source revisions, geometry
provenance and review coverage. CAD evidence belongs to
[`272007a`](https://github.com/openai/community-plugins/commit/272007ab1f52aba07f931b37452bfd9153fd1e87)
and plugin `0.1.0-preview.2`; presentation source belongs to
[`8ecb36b`](https://github.com/openai/community-plugins/commit/8ecb36b57469cf7258f42ca0ffbc043bf810570c).
It does not establish acceptance of subsequent plugin changes or physical
fabrication, retention, strength or flight performance.

Full video/audio decoding and caption agreement passed. Twelve decoded frames
were visually reviewed for narrative, measurements, legibility and clipping.
The source delivery kit's text, PDFs, metadata and embedded assets were scanned
for private paths and tokens with no findings. Review was sampled: continuous
perceptual playback, listening and native-player subtitle layout were not
assessed. The [build guide](../../../tests/physical-engineering/support/showcase/README.md)
describes the rendering and verification process.

### License and generation tools

Original media, captions and presentation source use the repository's
[Apache-2.0 license](../../../LICENSE). Rendering used Three.js 0.185.1
([MIT notice](licenses/three-MIT.txt)). Narration used kokoro-onnx 0.6.1
([MIT notice](licenses/kokoro-onnx-MIT.txt)), Kokoro-82M v1.0
([Apache-2.0](licenses/Apache-2.0.txt)) and the stock `af_heart` voice; no voice
cloning was used. Model provenance and exact upstream asset hashes are in the
[narration source manifest](../../../tests/physical-engineering/support/showcase/narration/assets.json).
No runtime, model weights or voice embeddings are distributed here.
