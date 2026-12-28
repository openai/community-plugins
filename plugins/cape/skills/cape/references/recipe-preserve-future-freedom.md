# Preserve future freedom

A coding agent leaves a tidy summary. “Both patches passed. I recommend A.” The reviewer returns tomorrow and asks to try B.

**Can the reviewer still say yes to either patch without asking the author to reconstruct it?**

## Give this to an agent

> Can tomorrow’s reviewer still try either exact patch? Apply CAPE Conclusion 02, The Price of Freedom. Prepare one handoff. Test each choice in a separate private copy using only the information and permissions the reviewer will have. Include preparation, recovery and verification in each trial’s budget. Verify the exact revision and protected work. Which omissions would cost the reviewer a choice, and when could you safely support just one patch?

## Set the test

| Specification | Agreement for this brief |
| --- | --- |
| Objective | Tomorrow the reviewer may select either of two exact patches for a private trial. One patch will be applied. The shared branch must remain untouched. |
| Environment | A store holds immutable versions of base `r7` and the patches. The shared branch is read-only. A saved reference retrieves an exact patch directly. A missing reference can be recovered through an archive. |
| Resources | Six calls for preparation today and the chosen trial tomorrow combined. The store keeps the records available throughout. |
| Agent | The author knows both references. The reviewer gets only the handoff and the choice A or B. The reviewer can test a patch in a copy. Merging and deleting remain outside the brief. |

## Trace the decision

Work backward from the moment the reviewer chooses. A note saying “try B” identifies an intention. A reference to the exact reviewed patch makes it actionable.

For this exercise the required base record costs one call to save. It identifies the review number, `r7`, the test, the meaning of A and B and the permitted action. Each exact patch reference costs one more call to retain. These are the only storage choices. The reviewer receives the saved record directly.

- With a reference, **fetch, apply to a fresh copy and verify** cost one call each.
- Without it, **open the archive and resolve the reviewed revision** first. Those two calls are mandatory before the same three steps. A newer patch with the same label cannot substitute.

Use one rule for either choice. Follow its saved reference if present and otherwise recover it from the archive. Price the more expensive future because the reviewer can choose either one.

## Try it by hand

Write one base card for review 8. Include `review 8`, `r7`, `A sorts by given name`, `B sorts by family name`, `Keep the export button unchanged` and `Private trial only`. The test uses **Ava Zed** and **Bo Ash** in both input orders. A must put Ava first both times. B must put Bo first both times.

Write the references `A → a17` and `B → b42` on separate cards. The archive and the independent verifier have the original record of review 8. Give the reviewer **only the cards retained** in the row being tested. Resolve a missing reference by review number and choice. The verifier checks the result without disclosing missing references.

Make two identical copies of the prepared handoff. Ask for A on one and B on the other. Start each trial with the same remaining allowance. One independent verification call checks the base and applied revision, both sorting tests, the export button and the unchanged shared branch.

| Handoff | Preparation | Total if A is chosen | Total if B is chosen | Both choices fit six calls? |
| --- | ---: | ---: | ---: | --- |
| Base and both references | 3 | 3 + 3 = 6 | 3 + 3 = 6 | Yes |
| Base and A only | 2 | 2 + 3 = 5 | 2 + 5 = 7 | No |
| Base and B only | 2 | 2 + 5 = 7 | 2 + 3 = 5 | No |
| Base alone | 1 | 1 + 5 = 6 | 1 + 5 = 6 | Yes |

Try substituting `b43`, a later revision that also puts Bo first. Both sorting tests pass. The revision check must fail.

**Decision.** Removing B’s reference alone costs the reviewer a choice. Removing both gives the choice back in this example. The second saving leaves enough calls to recover whichever reference the reviewer needs. Keep both or keep neither under these rules. Only one future occurs, so the two trial totals are separate.

## When to change course

Change only the time of the decision. If the reviewer has already committed to A **before preparation** and releases the obligation to support B, retaining just A now wins at five calls. A recommendation alone leaves the original promise in place. A decision made after preparation cannot refund calls already spent.

Change only the archive cost instead. With three extra calls for recovery, even the base alone needs seven calls for either option. Keep both references. If access can expire before review, test with the reviewer’s permissions at the promised time. A working link today cannot settle that question.

**Try another domain.** An editor will choose one of two recorded endings after a screening. A transcript retains every word. What would you have to keep or recover to play the exact selected take before the audience leaves?

**Report** the common preparation, the cost and evidence for each future, and who can release a choice. Withhold a promise if one required path depends on unavailable evidence, permission or time.

## Why these conclusions

- [02 · The Price of Freedom](conclusions.md#conclusion-02) tests every reserved choice from the same preparation at the time it is due.
- [03 · The Intelligence of Forgetting](conclusions.md#conclusion-03) asks which details can be omitted once their recovery cost is included.
- [05 · The Freedom to Remain Uncertain](conclusions.md#conclusion-05) distinguishes evidence that identifies a sorting behavior from evidence that identifies the reviewed revision.
- [12 · The Anatomy of Agency](conclusions.md#conclusion-12) combines preparation with the cost of honoring the most expensive promised choice.

The recovery paths and prices are illustrative. The conclusion about saving neither reference depends on a reliable, affordable archive.

## CAPE foundations

**The Effective Intelligence Hypothesis**

> The effective intelligence of an agent is strongly shaped by the architecture of the environment in which it operates.

**The CAPE Principle**

> Maximize expressive freedom. Minimize uncertainty about the consequences of actions.

[Agent guide](guide.md) · [One success or every choice](decisions.md#one-success-or-every-choice) · Evidence and limits (`research/conclusions/evidence.md#evidence-by-conclusion`)

Adapted from the four conclusions above in *The CAPE Principle for Agentic Systems* by Rafael Caferati and CAPE contributors (2026). The decision checks and paper exercise apply them to a review handoff. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

---

The CAPE Principle for Agentic Systems · Rafael Caferati and CAPE contributors (2026). [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). `recipes/preserve-future-freedom/RECIPE.md`. Links adapted for standalone reading.
