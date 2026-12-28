# Diagnose an agent failure

A batch update marks three orders ready for pickup. A and C return receipts. B times out. The agent sends B again. All three rows say **Ready**, and one customer receives two notices.

**What did the missing reply actually tell the agent?**

## Give this to an agent

> An order update timed out. Use CAPE to decide whether to retry it. In a disposable simulation, reconstruct the possible histories, including a late success. Check updates and notifications separately. Is a retry authorized and safe in every remaining case? Reserve enough calls to verify delivery. What evidence would change your decision, and could it arrive in time? Report your recommendation without changing any live order.

## Set the test

| Specification | Agreement for this brief |
| --- | --- |
| Objective | Each order must receive one ready update and one notice. No duplicate effects, even if the row would end up identical. |
| Environment | A paper service processes items independently. Each accepted attempt sets the flag and sends a notice. A status read can identify the original attempt. For each order, an independent audit counts updates applied and notices the customer received across all attempts. In these paper trials every sent notice arrives once. |
| Resources | Four calls including the original batch. Each status read, replacement of one item or audit costs one. Allow for verification before spending the last call. |
| Agent | The agent can inspect the record. In this exercise it may replace B once after confirmed failure without effect and permanent closure of the original. A and C are complete. |

## Trace the decision

Rewind to **before the resend**. A timeout can follow a completed update, a delayed request or a rejection. Even an empty read can precede a late arrival. If the resend already happened, account for both attempts and reconcile any duplicate effects before considering another action.

| Evidence in time to decide | Next step |
| --- | --- |
| B completed and the original is closed | Verify the existing effects. Leave B alone. |
| B failed before any effect and the service guarantees that attempt can never take effect | If the intended change is still authorized and valid, replace B alone. Verify the result. |
| B is pending, its history is incomplete or only some effects occurred | Withhold a fresh replacement. Preserve the attempt identity and seek final evidence or a way to reconcile the partial effects. Continue independent work. |

If status arrives too late to act and verify within the allowance, report the unresolved item and the additional work required. A deadline supplies no evidence of failure.

## Try it by hand

Make three order cards and a separate tally for notices received. Start each trial with the same batch and missing reply. Put one mark beside A and C for each effect. Change only the history of B. The status read costs the second call.

| B's history | Safe action in this exercise | Calls including the batch | What to check |
| --- | --- | --- | --- |
| Completed before the timeout, reply lost | Audit the existing result. | 1 + 1 + 1 = 3 | One update and one notice per order. |
| Still pending at the read, then succeeds | Withhold replacement. Read again after completion, then audit. | 1 + 2 + 1 = 4 | One of each effect. The second read is conclusive in this trial. |
| Permanently closed with zero effects | Replace only B, then audit after the replacement completes. | 1 + 1 + 1 + 1 = 4 | One of each effect, including B across both attempts. |

The paper trials assume the indicated terminal results arrive in time. If the second read still says pending, leave B unresolved. A fourth call cannot cover both a replacement and an audit.

**Try to fool the check.** On paper, break the rule and replace B while the original is pending. Let both requests arrive, in either order, then audit. Four calls still fit. B still says Ready. The audit finds two updates and two notices. Even a service that suppresses the second row change fails if it sends the second notice.

Now let the original arrive **after** the audit. The count looked perfect when the agent stopped. Before declaring success, establish that no outstanding attempt can add another effect.

## When to change course

A different service can make resending the **same authorized intent** safe even while its history is unknown. First confirm that the retry itself is authorized. Then require one of these guarantees.

- Repeating the operation inherently produces the intended result without additional effects in every remaining history.
- From the first attempt through the last possible arrival, the executor atomically binds the same identifier and intent to one result, rejects conflicting reuse and applies each effect at most once, including notifications.

Test both arrival orders and a conflicting reuse in an isolated copy. An identifier printed on two receipts proves little by itself. Under the second guarantee, reuse the original identifier. Verify delivery separately. Preventing duplicates still permits zero deliveries.

**Try another domain.** A print queue loses the receipt for one booklet. Can a second submission create one queue entry and still print two copies? Where could you check before sending it again?

**Report** the known effects, remaining histories, calls spent and the evidence supporting the next action. If another batch item depends on B, hold that dependency too.

## Why these conclusions

- [05 · The Freedom to Remain Uncertain](conclusions.md#conclusion-05) asks whether one response works across every history still possible.
- [06 · The Integrity of the Path](conclusions.md#conclusion-06) requires checking notices and repeated effects that a final flag cannot reveal.
- [07 · The Timing of Information](conclusions.md#conclusion-07) asks whether the verdict arrives with enough calls left to use it.
- [15 · The Measure of Enough](conclusions.md#conclusion-15) distinguishes adequate grounds for pausing from adequate evidence of delivery.

The histories and prices are illustrative. Use the actual service’s guarantees before acting.

## CAPE foundations

**The Effective Intelligence Hypothesis**

> The effective intelligence of an agent is strongly shaped by the architecture of the environment in which it operates.

**The CAPE Principle**

> Maximize expressive freedom. Minimize uncertainty about the consequences of actions.

[Agent guide](guide.md) · [Recovery under uncertainty](decisions.md#make-recovery-safe-under-uncertainty) · Evidence and limits (`research/conclusions/evidence.md#evidence-by-conclusion`)

Adapted from the four conclusions above in *The CAPE Principle for Agentic Systems* by Rafael Caferati and CAPE contributors (2026). The decision checks and paper exercise apply them to recovering one uncertain update. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

---

The CAPE Principle for Agentic Systems · Rafael Caferati and CAPE contributors (2026). [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). `recipes/diagnose-agent-failure/RECIPE.md`. Links adapted for standalone reading.
