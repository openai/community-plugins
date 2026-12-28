# Eliminate unnecessary work

“Move the episode to Friday. For this one, turn captions on by default.”

Why must the agent fetch the poster and audio track just to send them back unchanged? One shortcut removes both reads. Another saves the same two calls and quietly drops the editor’s exception.

## Give this to an agent

> Use CAPE Conclusion 14, The Architecture of Capacity, to find work our API makes the agent repeat. What could the API preserve automatically while still allowing deliberate exceptions? Compare the full cost of each route under the same permissions and budget. Using only the supplied evidence, which change, if any, would you recommend? Show what the saving would let us verify and what would change your advice.

## Set the test

Supply the brief, allowed operations, limits and records of what each route actually saved. This fictional video service uses illustrative call prices. The exercise grants no permission to change a service.

| Specification | Agreement for this brief |
| --- | --- |
| Objective | Verify Friday and captions on. Keep the poster and audio track unchanged. Restore the test copy and verify restoration. If possible, also check the first caption on a phone. |
| Environment | Each trial gets a fresh, isolated copy of the same episode. The update takes effect in a single step. No competing writes, publication or notifications. An independent inspector can compare the stored settings with the original. |
| Resources | Seven calls per trial, including setup and recovery. The phone check needs two calls from this same allowance. |
| Agent | The same agent can try one update per copy, inspect it, preview it and reset it. It starts each trial without records from other copies. Only the editor can approve a live change. |

## Trace the decision

Find the operation that first creates the repeated work. Here the existing API requires every field on every update. Compare a date change alone with a date change that also turns captions on. Give each request, route and client its own trial.

- **Replace.** Supply all four values, including the current caption setting if the editor only changes the date.
- **Patch.** Supply only the requested changes. The service preserves every omitted setting.
- **Date filter.** A shared rule accepts the request but saves only the day. Both the web editor and the import tool use it.

A date change alone passes through all three routes. Ask both clients to enable captions as well. The same filter now drops both requests for captions. If the only record is a success reply, get an independent readback before recommending the shortcut.

## Try it by hand

Write four values on a card in the order day, captions, poster, audio. Start at `Tue off P7 A3`. Cover the last two values. The agent sees the day and caption setting when it opens the copy. Before the write, each covered value requires its own read. Only replacement needs both.

Charge one call each to open, write, check all four stored values, reset to the original snapshot and confirm all four original values. Each extra read also costs one call. All three writes report success. Reserve two calls for recovery even if the check fails.

| Route | Open | Reads | Write | Check | Reset and confirm | Total without preview | Independent readback |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Replace | 1 | 2 | 1 | 1 | 2 | 7 | `Fri on P7 A3` |
| Patch | 1 | 0 | 1 | 1 | 2 | 5 | `Fri on P7 A3` |
| Date filter | 1 | 0 | 1 | 1 | 2 | 5 | `Fri off P7 A3` |

**What can you verify with the two saved calls?** After a correct readback and before reset, request a phone preview and inspect its first cue if both calls fit. In this exercise the cue should read “Welcome.” The player shows a blank line on either correct copy.

Reset each copy. All three final checks return `Tue off P7 A3`.

**Recommend the patch for this brief.** It preserves the exception and lets the agent catch a playback problem within seven calls. Replacement also saves the correct settings but leaves playback untested at this allowance. The filter fails the brief even though it costs five calls. Report the missing cue separately. The preview alone cannot identify its cause.

## When to change course

- **Six calls.** The patch still covers the update and recovery. One spare call cannot complete the phone check. Replacement would exceed the allowance.
- **Nine calls.** Both correct routes can check playback. For a one-off job, keep the existing replacement if the two calls have no other value and adding a patch would require engineering work.
- **A recurring job.** Count how many updates need those reads. Price design and rollout once, then account for maintenance and tests across callers. The call count alone tells us little about server costs or the return on building the feature.

If only replacement is available, reserve the cost of checking and restoring the copy before writing. Defer the edit if that full route exceeds the allowance. Report the preserved values, the exception, the full cost and what you verified with any saving. Keep a date-only case and a deliberate override as regression tests.

## Why these conclusions

- [14 · The Architecture of Capacity](conclusions.md#conclusion-14) asks whether reading settings and checking playback compete for the same allowance. Saving reads cannot grant access to a separately restricted preview.
- [11 · The Purpose of Efficiency](conclusions.md#conclusion-11) asks which additional check the agent can afford and actually performs. At nine calls the saving changes no verified outcome here.
- [08 · The Duality of a Shared Rule](conclusions.md#conclusion-08) sends the exception through both clients. A single shared filter can discard the same instruction everywhere it applies.

## CAPE foundations

**The Effective Intelligence Hypothesis**

> The effective intelligence of an agent is strongly shaped by the architecture of the environment in which it operates.

**The CAPE Principle**

> Maximize expressive freedom. Minimize uncertainty about the consequences of actions.

[Agent guide](guide.md) · Remove recurring work at its source (`REFERENCE.md#remove-recurring-work-at-its-source`) · Evidence and limits (`research/conclusions/evidence.md#evidence-by-conclusion`)

Adapted from the three conclusions above in *The CAPE Principle for Agentic Systems* by Rafael Caferati and CAPE contributors (2026). The paper exercise applies them to a video settings API. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

---

The CAPE Principle for Agentic Systems · Rafael Caferati and CAPE contributors (2026). [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). `recipes/eliminate-unnecessary-work/RECIPE.md`. Links adapted for standalone reading.
