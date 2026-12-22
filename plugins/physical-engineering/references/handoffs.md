# Hand work to another engineer or session

A handoff can be a request for one measurement. Use the project's existing notes or `handoff.md`. Link to the exact files and keep the original request alongside the answer. Include only what the recipient needs and may receive. Compare the received files and record names against an independently retained inventory. A missing record can hide an entire dependency even when every remaining hash matches.

[Follow the Studio handoff](lantern-65-studio/README.md) from a board outline through a motor assignment to two independently simulated flights. Decide what to repeat when the board moves.

## Request and return template

| When | What to write |
| --- | --- |
| Request | Who needs which decision? Identify the owner of the next edit, the variant and revision, what must stay fixed and what may change. |
| Inputs | Link the native sources, selected exports, relevant [file records](tool-exchange.md#keep-an-export-or-analysis-tied-to-its-inputs) and installed frame. Identify estimates, missing data and prior failures. |
| Check | Name the quantity, location, units, conditions, limit and method. For exploration, say which alternatives to compare. Specify the evidence to return. |
| Return | Identify the revision actually checked. Give the result, margin or uncertainty, evidence location, replay steps and remaining assumptions. State the decision or blocker, next owner and trigger for rechecking. |

## Receive work and resolve changes

1. Confirm the returned files match the requested variant and current sources. Check one known dimension and an asymmetric feature, or trace a signal from its pin to its destination. Resolve an ambiguous datum or missing interface before using it.
2. For parallel work, issue the same baseline to each owner. Compare each proposed change with that baseline and with the current revision. If both owners changed the same interface, reconcile it in the controlling native source and reissue the interface before combining exports.
3. [Trace affected evidence](tool-exchange.md#trace-a-change-through-the-project). Keep failures and superseded results. Record whether the original question is answered, blocked or superseded. Leave a revision and an action for every open item. Keep new work beside a delivery with a fixed inventory.

## What crosses each interface

- **Mechanical to electrical.** Send the board outline, mounting datums, height and routing keepouts, connector access and service travel. Identify where the PCB designer may move parts.
- **Electrical to mechanical.** Return the fitted variant, populated solid, BOM, placements, component references and installed transform. Flag missing models. Distinguish footprint origins, pin one and mating centers.
- **Design to analysis.** Link the relevant occurrence, pin, net or load path to the [simulation](simulation.md). Include material and operating assumptions and the measurement requested.
- **Analysis to design.** Identify the controlling part and location or time. For a load, give the point, frame, direction, units and simultaneous loads at that instant. Independent peaks can describe different operating conditions.
- **Test to analysis.** Record the as-built unit, substitutions, setup and uncertainty. Compare the same quantity under matching conditions. Keep discrepancies and request the measurement that would resolve them.

## Example exchange

In the [connector walkthrough](indicator-enclosure.md), a placement row and a mating center differ by 1.27 mm.

> **Electrical requests a fit check.** Hold the board fixed. Can a technician insert the plug straight down through the cover with at least 0.50 mm clearance to the expanded plug envelope?
>
> **Mechanical returns the revision.** J1's origin is pin one. Center the opening at the midpoint (3, 8.73) mm in board coordinates. The revised opening clears the assumed path by 0.550 mm, leaving 0.050 mm margin. Electrical should confirm the mating part and return any placement change for another check.

In the project, link both cover versions, the board and placement row, the envelope and the measured gaps. A recipient should be able to repeat the decision without the original chat.
