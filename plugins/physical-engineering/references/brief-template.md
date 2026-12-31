# Engineering brief

Start with the decision the next engineer needs to make. Fill in the fields that affect it. Keep unknowns visible.

| Question | What to record |
| --- | --- |
| What are we deciding? | Intended use, proposed change, what must stay fixed, who decides next and what evidence they need. |
| Which design? | Item IDs, revision, configuration, source owner, native editor or PLM record, selected export and source date. |
| What meets what? | Datums, axes, units, installed transforms, mounting and electrical interfaces, intentional contacts, travel, service access and keepouts. |
| What counts as passing? | For each requirement, name the property, limit, tolerance, operating conditions, method and evidence file. |
| What assumptions matter? | Drawing vs measurement vs estimate, missing models, material and process, loads, environment and uncertainty. |
| What else depends on this? | Circuits, analyses, scripts, suppliers, approved alternates, build quantity and tests affected by a revision. |
| What should travel? | Editable source, exchange formats, reports, BOM and rebuild instructions. Identify private files, allowed recipients and decisions that need approval. |

## Example brief

> A technician must replace a plant monitor battery without disturbing the probe. Keep the existing mounting holes. Compare a removable cover with a sliding tray. Show the removal path with the cables installed. The battery must last 30 days between changes. Use the measured current profile if available and label any estimate. Recommend a prototype, list the parts that change and give me a bench test for each unresolved requirement.

The [battery exercise](tool-exchange.md#keep-an-export-or-analysis-tied-to-its-inputs) shows how firmware timing can change that mechanical decision. Ventilation, condensation and reading accuracy need separate tests.

Use the [handoff template](handoffs.md) when work crosses disciplines and the [exchange guide](tool-exchange.md) to record inputs and outputs. For [assemblies](assembly-designs.md), put measured limits in `assembly.json` and decisions in `handoff.md`. For a [single-part study](custom-part.md), put supported checks in the requirements JSON and save the human brief in `src/brief.md`. When requirements change, preserve the original result and measure the old geometry against the new limits before revising it.
