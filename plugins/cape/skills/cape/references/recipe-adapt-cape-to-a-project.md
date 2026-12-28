# Adapt CAPE to a project

A language designer wants to let an artist dim one letter without changing the others. A reviewer needs to catch a letter going dark for a single frame. Both work on the same animated title. **Which instructions does each of them need?**

## Give this to an agent

> Which of the supplied CAPE conclusions would change a decision in our project? Draft a standalone CAPE.md or propose only the missing lines for our AGENTS.md. Begin a standalone brief with both supplied CAPE foundations verbatim, labeled as hypothesis and design guidance. If nothing needs adding, explain why. Preserve existing instructions, exceptions and approval rights. Give me the evidence, limits and a test for each recommendation. What did you leave out, and what would change your selection? Keep the source, credit, license and a record of changes with adapted text. Return the draft for review without editing files.

## Set the test

Supply the project brief, current instructions, available evidence and either the CAPE conclusions with their limits or the complete CAPE skill. Say which file you want. For a standalone brief, supply both foundations below as well. If a decision depends on missing material, name it before proposing a rule.

| Specification | What to establish |
| --- | --- |
| Objective | Which decision must the next reader make? What choice or exception must survive? |
| Environment | Which operations, guarantees and records are available on every relevant route? |
| Resources | Count what it takes to apply and check the advice within the project's allowance. |
| Agent | Identify what the reader can see, what they may propose and who may approve a change. |

## Trace the decision

1. **Write the decision first.** Find two cases where the advice could lead to different choices. Name the observation that separates them.
2. **Try deleting the instruction.** Would the reader lose a necessary choice, safeguard or test? Keep the conditions that make the difference. Cut advice that changes neither decision. Leave existing requirements in place. Flag conflicts for the person who owns them.
3. **Choose the destination.** Begin a standalone **CAPE.md** with both statements under **CAPE foundations** below, verbatim, labeled as hypothesis and design guidance. For an existing **AGENTS.md**, show the insertion point and only the proposed addition. Keep the reasons for omissions in the review notes.
4. **Check the handoff.** Give another reader the proposed guidance in context and try both cases. Include essential conditions in the text even offline. Keep a source reference for later questions. Once approved, attach the project file to the task or explicitly ask the agent to read it where accessible. Confirm it can identify the exception. A filename alone cannot ensure that.

## Try it by hand

These fictional briefs share three letters, A, B and C. The agent may draft text and compare paper records only.

### A new programming language · CAPE.md

**Brief.** Let a designer set one brightness for all three letters in one statement and vary any one letter with one more. Only the finished frame matters. The language team chooses the syntax.

**Select 09.** The choice is whether a group assignment permits a local override. **Omit 06’s history check.** No intermediate frame is visible or part of this promise.

**Proposed excerpt after the foundations**

> Set the brightness of A, B and C together in one statement. Allow one more statement to override any one letter without changing the other two. Compare the finished levels with the requested triple, testing each position. Leave the syntax to the language team.

Start each cue at `0 0 0`. In both designs a group assignment sets all letters to the same level. The second design also lets a later assignment override a single letter. Set the group to 4, then dim a letter to 1 where requested. Compare each finished frame with the target by hand.

| Requested levels | Group only | Group with optional override |
| --- | --- | --- |
| `4 4 4` | 1 statement | 1 statement |
| `1 4 4` | Unavailable | 2 statements |
| `4 1 4` | Unavailable | 2 statements |
| `4 4 1` | Unavailable | 2 statements |

Choose the second design. Four comparisons per design establish these cases only. A group-only program always ends with three equal levels, however often it repeats the command. Deleting “any one letter” could let a shortcut just for B pass a single example. Keep the choice of letter open.

### An existing preview workflow · AGENTS.md

**Brief.** The language now supports all four cues. The owner requires B to stay lit throughout a simulated fade. Only an approved final frame may go dark. The project already says “Use the simulator only. Only the director can approve a dark ending for a specific cue and revision.” Keep that line exactly.

**Select 06 and 03.** The review needs the entire fade and the identity of the approved revision. **Omit 09.** The reviewer has no language design decision to make.

**Proposed addition immediately after the existing line**

> Check B in every frame of the simulated fade. B must stay above zero except in the last frame of a cue whose dark ending the director approved for this exact revision. Compare the complete frame trace with the approval record. If required evidence is missing, withhold a pass and report the gap.

Allow two reads per trial of cue K, revision 5. One gives the complete three-frame trace. The other gives the director’s register. A dash means the register confirms no approval.

| B across three frames | Approved dark ending | Expected review |
| --- | --- | --- |
| `4 2 1` | — | Pass |
| `4 0 1` | — | Fail |
| `4 2 0` | K, revision 5 | Pass |
| `4 2 0` | K, revision 4 | Fail |

Eight reads across four independent trials. Checking only the endpoints misses the blackout in trial two. Shortening the rule to “never go dark” rejects the approved ending. Keeping only “approved” makes the last two cases indistinguishable.

## When to change course

If the owner changes the brief to checking **only the final level**, omit 06’s intermediate-frame test. Trial two now passes. Keep 03’s exact approval check for a dark ending. Trial four still fails.

Return to the original brief. Suppose the simulator enforces the full rule on every preview and import. Inspect that guarantee and challenge both routes with the four trials. Passing examples alone cannot establish coverage. If the guarantee holds and the reviewer has no further decision, propose **no addition**. If imports bypass it, keep the check for imports.

Report the proposed text, where it belongs, the cases that justify it and any untested route. Keep the source, credit, terms and a description of changes with adapted CAPE writing.

## Why these conclusions

- [09 · The Architecture of Expression](conclusions.md#conclusion-09) tests whether the shared command keeps every requested exception within the same statement limit.
- [06 · The Integrity of the Path](conclusions.md#conclusion-06) changes the evidence from endpoints to a complete trace when the promise covers every frame.
- [03 · The Intelligence of Forgetting](conclusions.md#conclusion-03) tests compression against the next decision. Keep the cue and revision or a reliable way to recover them before review.

## CAPE foundations

**The Effective Intelligence Hypothesis**

> The effective intelligence of an agent is strongly shaped by the architecture of the environment in which it operates.

**The CAPE Principle**

> Maximize expressive freedom. Minimize uncertainty about the consequences of actions.

[Agent guide](guide.md) · How CAPE selects guidance (`REFERENCE.md#apply-cape-to-its-own-documentation`) · Evidence and limits (`research/conclusions/evidence.md#evidence-by-conclusion`)

Adapted from the three conclusions above and the CAPE Reference in *The CAPE Principle for Agentic Systems* by Rafael Caferati and CAPE contributors (2026). The examples turn the selection rule into guidance for a language and a review workflow. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

---

The CAPE Principle for Agentic Systems · Rafael Caferati and CAPE contributors (2026). [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). `recipes/adapt-cape-to-a-project/RECIPE.md`. Links adapted for standalone reading.
