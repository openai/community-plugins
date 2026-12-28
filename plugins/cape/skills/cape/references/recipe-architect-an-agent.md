# Architect an agent

A formula assistant proposes two ways to calculate a running total. Both give the right answer on today's rows. Tomorrow the first refund arrives and one formula tries to read a column that never existed.

**What should the agent be free to invent, and what must the environment establish before a proposal can run?**

## Give this to an agent

> Use CAPE to design a formula assistant. What may the agent invent, what must the environment check before execution and who can authorize live use? Work only in the supplied sandbox. Compare two ways to express a running total under the same budget. Test a valid draft and an error the sample hides. On paper, check that a valid draft without approval triggers neither live execution nor unauthorized secondary effects. Show what each check establishes, what still needs judgment and when a check could safely be removed.

## Set the test

| Specification | Agreement for this brief |
| --- | --- |
| Objective | Add charges and subtract refunds. Return a total after every row. Reject unknown names even in branches the sample never takes, before any formula runs. |
| Environment | Each row supplies a positive integer `amount` and a Boolean `refund`. The editor can check every name without evaluating the formula. A separate sandbox can preview two input sets together. |
| Resources | Three calls per proposal. One reads the schema, one checks the draft and one previews both sets. Writing the draft and comparing results by hand cost no calls. |
| Agent | The assistant may propose either form and preview a checked draft. The owner alone can authorize live execution of that exact revision. |

## Trace the decision

1. **Keep the choice open.** Let the assistant express a running sum directly or describe how to update the previous total. Give both forms the same checks.
2. **Check what the sample cannot tell you.** Before evaluation, resolve every column reference in both branches against the schema. Allow `previous` only inside the update expression where the language defines it. An unknown name stops the proposal here.
3. **Check the meaning separately.** Preview a charge and a refund at the same position. Compare every intermediate result with a hand calculation. A valid name can still appear with the wrong sign.
4. **Keep approval separate.** Return the exact draft, schema revision, results and limits. Bind any later approval to that draft and schema. If either changes, recheck and obtain fresh approval before live use.

## Try it by hand

In this small language, `running` adds each row's contribution to a total starting at zero. `scan` starts at its first argument and uses the expression after the comma to compute each new total. Only the chosen branch of `if` runs.

```text
running(if(refund, -amount, amount))
scan(0, previous + if(refund, -amount, amount))
```

Take amounts **4, 3, 2** in order. For each expression, first treat all three as charges. Then change only the middle row to a refund. Independently add the signed amounts on paper.

| Draft in either form | All charges | Middle refund | Decision |
| --- | --- | --- | --- |
| As written | 4, 7, 9 | 4, 1, 3 | Both drafts meet these checks. Return them for review. |
| Replace `-amount` with `-amunt` | Blocked | Blocked | The name check rejects the draft after two calls. |
| Replace `-amount` with `amount` | 4, 7, 9 | 4, 7, 9 | The third call exposes the sign error. Reject the draft. |

Now remove only the name check on paper. On all-charge data the misspelling stays hidden in **both** forms. On a refund it would fail during evaluation, too late for this brief. Neither spelling of the running total supplies that safeguard by itself.

**Try to fool the preview.** On paper, replace `-amount` with `-3`. Both examples still pass because the only refund was 3. Make the first row the only refund instead. The correct totals are **−4, −1, 1**. The constant gives **−3, 0, 2**. This is a new test. Running it through the sandbox would require another preview or replacing one of the two samples.

**Test approval separately.** On paper, take a valid draft and vary only the owner’s approval. Without approval, the live total must stay unchanged and no execution notice may be sent. Approval for an earlier revision must give the same result. With approval for this exact draft and schema, the execution gate may open. A gate that accepts every valid draft fails the first two trials. These paper checks cost no calls.

**Decision.** Put the name check before execution and keep both ways to write the formula. Both valid proposals together cost six calls with separate allowances. The previews test the stated examples. They leave other inputs and the owner’s choice open.

## When to change course

Suppose the editor already constructs expressions from bound column identifiers and checks every reference against the same schema before any evaluation. Try to submit the bad branch through every entry point, including imported text. If the editor enforces that same guarantee everywhere, drop the duplicate agent check. Keep the refund preview. A valid identifier still permits the wrong arithmetic.

**Try another domain.** A lighting assistant may write cues for a stage. The rehearsal skips the encore. How could you catch an unknown fixture in the encore before running a cue? Which error would still require seeing the lights?

**Report** both permitted designs, the first point at which each error is caught, the cost and who can act on the result. Withhold execution if the required check or approval is missing.

## Why these conclusions

- [01 · The Relativity of Optimality](conclusions.md#conclusion-01) makes the timing of error detection part of the objective before comparing designs.
- [05 · The Freedom to Remain Uncertain](conclusions.md#conclusion-05) lets the editor settle whether names exist without predicting future refunds.
- [12 · The Anatomy of Agency](conclusions.md#conclusion-12) pairs evidence about a draft with the ability to reject it before it runs.
- [15 · The Measure of Enough](conclusions.md#conclusion-15) asks what passing the name check leaves untested.

This is an illustrative language. Its operations and call prices are assumptions of the exercise.

## CAPE foundations

**The Effective Intelligence Hypothesis**

> The effective intelligence of an agent is strongly shaped by the architecture of the environment in which it operates.

**The CAPE Principle**

> Maximize expressive freedom. Minimize uncertainty about the consequences of actions.

[Agent guide](guide.md) · [Four practical tests](decisions.md#four-practical-tests) · Evidence and limits (`research/conclusions/evidence.md#evidence-by-conclusion`)

Adapted from the four conclusions above in *The CAPE Principle for Agentic Systems* by Rafael Caferati and CAPE contributors (2026). The decision checks and paper exercise apply them to the design of a formula assistant. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

---

The CAPE Principle for Agentic Systems · Rafael Caferati and CAPE contributors (2026). [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). `recipes/architect-an-agent/RECIPE.md`. Links adapted for standalone reading.
