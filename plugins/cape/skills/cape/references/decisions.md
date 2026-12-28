# CAPE decisions

## Selected guidance

### One success or every choice

Suppose a draft must preserve several components. For this comparison, obtaining and using the signal costs nothing and leaves the available layouts unchanged. In one file state, layouts A and B work. In another, A and C work. Each layout is a meaningful choice. The agent sees the same signal in both states.

| Promise | Does the signal suffice? | Reason |
| --- | --- | --- |
| Deliver one valid layout | Yes | A works in both states. |
| Keep every valid layout selectable | No | B would fail in the second state and C in the first. One bit identifying the state restores the missing choice. |

Let $D(h)$ be the set of authorized, affordable responses that guarantee success in history $h$. Let $H(z)$ contain all histories consistent with the signal $z$ available at decision time. The safe responses on that evidence are

$$
D^*(z)=\bigcap_{h\in H(z)}D(h).
$$

For a finite decision with a lookup table the agent can use within budget (`FORMALISM.md#4-information-and-choice`), a guaranteed response exists for every signal exactly when every reachable group has a nonempty intersection. The agent must respond alike to identical evidence. Conversely, choosing one common response per group gives a policy. A unique exact answer is a special case. All histories in the group must then agree on that answer.

**Checking pairs alone can miss a conflict.** Each pair of menus among {A, B}, {B, C} and {A, C} overlaps. No single command works across all three.

**Preserving every choice is stricter.** If each command selects a distinct intended result directly, the intersection must equal every menu in the group. This holds exactly when those menus are identical. When the executor can safely select an implementation, compare the intentions the caller can still select. Several internal routes to the same result may be interchangeable.

**What is the minimum signal?** Assume a finite, nonempty set of possible states. Every menu is nonempty. Each command directly selects a distinct choice and has the same meaning across states. A writer who knows the state sends one fixed-length message. It is the reader’s only information about that state. To guarantee one result, find the smallest set of commands that intersects every menu. One message per selected command suffices, and any successful decoder supplies such a set. To preserve every choice, send one distinct message per distinct menu. If A always works and any subset of $k$ optional layouts may work, the first task needs no distinguishing bits and the second needs $k$ fixed-length bits. If encoding, sending or using the message consumes resources, recheck which choices remain affordable.

For a sequence, test a whole policy that can branch on evidence available later. A common first step can leave an impossible decision tomorrow. Include the cost of discovering and using the policy. An existence proof leaves the behavior of a particular agent open.

### Three layers of freedom

| Layer | Question | Where to intervene |
| --- | --- | --- |
| **Available freedom** | Does any permitted strategy reach the intended outcome? | Check the available operations, information, authority and ways to combine them. |
| **Effective freedom** | Can a suitable strategy finish and verify the result within budget? | Reduce mandatory work, change strategies or revisit the resource limit. |
| **Realized freedom** | Did this agent discover, select and execute such a strategy? | Locate the first consequential divergence in its observations, choices or execution. |

Consider the five drafts again.

- Permission to create drafts alone leaves publication outside the authorized set. More computation cannot grant it.
- If each verified draft requires two calls and batching is unavailable, eight calls pay for four. Delivering all five requires ten.
- If a permitted operation can deliver and verify all five in eight calls, overlooking it leaves an affordable choice unrealized.

For **reliable expressive freedom**, require one strategy that works across every allowed disturbance within budget. It may branch on evidence available in time. A different solution for each hidden history is insufficient if the agent cannot tell which history occurred. Distinguish a safe stop from guaranteed delivery.

Use the same success criterion when comparing the three layers. An agent can get lucky on a task it could never guarantee. Compare expected scores against expected scores, and guarantees against guarantees.

Compare **which outcomes** fit the budget. In Pattern Foundry (`demonstrations/pattern-foundry/README.md`), each of the two fixed brushes can produce 2,517 patterns with a budget of four operations. A retrospective comparison (`demonstrations/pattern-foundry/README.md#after-the-freeze--which-choices-differ`) found only 1,075 in common. A change of brief can reverse which brush gives the designer more useful choices.

**The value of expressive freedom depends on the agent's ability to discover and exercise it.** Test expressibility by exhibiting a working strategy. Test discoverability by observing unaided choices. In a separate comparison, try supplying the strategy and include the cost of doing so. A failure to deliver by itself cannot tell you which decision failed.

**Choosing between designs (`research/methodology/architectural-decisions.md#shared-evaluation-contract`).** Identify which choices must remain available, when they must remain available, the reliability each requires and the consequences that must remain bounded. Check those commitments individually. Among the designs that preserve them, compare what the intended agent can verify and deliver under the full resource limits.

If the user will choose later, test the alternatives from the same prepared state (`FORMALISM.md#4-information-and-choice`). A higher count or average can conceal the loss of a required choice. The reliability-preservation corollary (`research/mathematics/guarantee-preservation.md#reliability-preservation`) gives a stronger test. Keeping every intention within reach at every threshold it previously met is equivalent to preserving or improving each intention’s best achievable reliability.

Preserving the reliability of each individual choice does not guarantee the preservation of the freedom to choose among them (`research/mathematics/future-freedom.md#how-much-can-an-average-conceal`).

### Four practical tests

The four specifications (`REFERENCE.md#the-four-fundamental-specifications`) describe the situation. Use these tests to decide what to change.

#### 1. Optimality depends on the objective

**The optimality of an interface lies in the relationship between what it makes possible and what intelligence seeks to accomplish.** Name [the objective and the criterion](conclusions.md#conclusion-01) before ranking tools, languages or workflows. Compare actual capabilities, libraries, feedback and costs. In CAPE 11E (`experiments/prediction/11e-design/evidence/RESULTS.md`), a preview won on mean delivery. A recovery feature won on the share of jobs guaranteed to succeed across all four simulated presses. Specify which promise matters.

#### 2. Preserve future freedom

**Freedom can be consumed by the very actions through which it is exercised.** Preserve the user's ability to choose until the decision is due. Check that the information needed to choose will still be available and each promised option will still be executable.

[One policy](conclusions.md#conclusion-02) must be able to select and execute the right plan after the request arrives. Count the cost of storing and selecting plans and enforcing any restriction on requests (`FORMALISM.md#cost-of-restricting-requests`). If requests outside the offered menu can still arrive, the same policy needs an affordable, authorized response to each of them. A permitted refusal can preserve a safeguard while leaving a request undelivered.

For a choice of one alternative, test every branch from the **same prepared state**. Add preparation, the most expensive remaining branch, publication and verification. If the budget is 43 calls, spending 36 now and needing up to 9 to recover a draft plus 2 to publish and verify requires 47. Saving one extra draft for 1 call can reduce the worst recovery cost to 4, bringing the total to 43. For delivery of all alternatives, cost the joint plan.

In The Last Cut (`demonstrations/last-cut/README.md#experiment-b--choosing-later`), an artisan with pieces of four and six metres could make either exhibition if the client chose before the second delivery. No single second delivery kept both choices open.

To price the delay (`FORMALISM.md#4-information-and-choice`), compare the cheapest plan that keeps every choice open with the most expensive of the individually optimal plans. A retrospective count (`demonstrations/last-cut/README.md#experiment-d--when-flexibility-costs-more`) found no premium in 46 of 64 fee settings and an extra cost in 18 when a final cut was available. Without that cut, no budget could keep the promise.

#### 3. Preserve sufficient information

**An agent can remain uncertain about the world while being completely certain about what it should do.**

Group [histories that look identical](conclusions.md#conclusion-05) through the interface. Check for a response that works in **every** history in the group. If none exists, retain the missing distinction, recover it in time or change the operation so one response works throughout the group.

A display that keeps the highest revision shows 5 after either `5, 2` or `5, 3`. That is enough to process revision 6. Withdrawing 5 requires the runner-up. Repeated withdrawals may require the whole history or a way to recover it. The harder question is how the agent [discovers a representation](conclusions.md#conclusion-03) that retains what future requests need.

#### 4. Verify the history the objective requires

**A correct final state does not establish that the process that produced it was correct.** Decide which intermediate effects matter, to whom and for how long. If the work must stay in the background, protect the user's focus, pointer and selection. If collaborators must never see partial work, stage privately and publish only the authorized result.

Use a trace, an independent observer or a tested guarantee covering the relevant transitions. A final screenshot cannot establish uninterrupted protection. Two implementations can agree on the same error (`research/conclusions/06-correctness-and-history.md#could-the-checker-disagree`). If historical evidence is unavailable, distinguish what you verified at the end from what you cannot establish about the path.

In The Search Desk (`demonstrations/search-desk/README.md#how-much-must-a-reviewer-know`), a fresh reply can hide an earlier stale write. Local guards and a shared gate run the same number of checks. A gate saves review work only if verifying that every relevant write passes through it costs less than checking each guard.

### Make recovery safe under uncertainty

> **An environment can eliminate the need to answer a question by making its answer irrelevant to the correct action.**

A request to create one draft loses its reply. The draft might exist, the request might arrive late or the write might have failed. An empty read cannot rule out late arrival.

An interface can make a retry safe by atomically binding an identifier to the authorized intent and one result. It must reject conflicting reuse and apply each authorized effect at most once, including secondary effects. These protections must hold from the first attempt through the last possible arrival. For example, if creating a draft also sends a notification, two attempts might return the same draft ID yet notify the recipient twice. Test both arrival orders and independently verify that each produces one draft and one notification.

A stable identifier alone supplies no such protection. Without that guarantee, a replacement requires evidence that the original had no effect and can no longer take effect. The [agent guide](guide.md#make-recovery-safe-under-uncertainty) gives the decision rule. The cost comparison (`research/conclusions/12-choosing-and-acting.md#one-request-two-ways-to-restore-the-choice`) includes what the caller must learn and what the executor must remember.

### Worked example · From exploration to approval

A user requests five distinct homepage drafts that preserve eleven customized avatars. The approved page must remain untouched. The work must run in the background.

1. **Inspect.** Record the approved revision and expected identities. Check whether a fresh instance inherits the overrides. If it loses them, try a verified copy. Confirm that the chosen operation leaves the user's session undisturbed. If no route can guarantee background work, pause the affected operations before starting them. Continue work that respects the constraint.
2. **Explore.** Vary composition, typography and layout in isolated drafts. Compare the five against the brief, verify the eleven identities in each and make every alternative available for review. If the user asked only for alternatives, finish here.
3. **Commit when authorized.** A stated favorite alone does not authorize publication. If the user authorizes publishing a specific revision, recheck the source and destination. Resolve material changes to either before publishing exactly once. Preserve other drafts and previous entries unless their removal is authorized.
4. **Verify.** Read back the destination. Compare the published revision, identities, entry count and prior state. Use a render to check appearance and structured data to distinguish two similar-looking avatars. Use separate evidence for the background guarantee.

### Test the advice

Before comparing interfaces, fix the agent, workload, budget, permissions, disturbances and success criteria. Vary the feature of interest. Separate outcomes reachable in both conditions from newly reachable ones. Compare delivery at equal budget or cost at equivalent quality and reliability. Count failures, interruptions, verification and recovery. Keep tokens, tool calls, elapsed time and other costs separate unless you have a defensible conversion.

Keep the design advice, mathematical results, observations and predictions distinct. **Can we predict which interface will improve delivery before the agent uses it?** This remains open. CAPE 11E (`experiments/prediction/11e-design/evidence/RESULTS.md`) selected the best design for mean delivery but overestimated its gain by 5.90 percentage points. CAPE 11D (`experiments/prediction/11d-transfer/evidence/RESULTS.md`) missed its main transfer test.

Ask how much improvement the comparator leaves possible. A poor forecast can still select the best design. If a fixed reply matches the worker, first check whether the task can distinguish effective use of the interface. Choose a research protocol (`research/methodology/README.md`) for environmental sensitivity, architectural decisions or the effect of giving an agent the guide.

Use contrary evidence to challenge a recommendation. The adversarial studies (`docs/series/adversarial/REVIEW.md`) used scripted agents. Their results rule out unconditional claims about those interventions.

- **A2 · Accurate forecasts.** A preview helped a one-step planner on 100 of 625 tables, hurt on 100 and tied on 425. Check whether the agent uses the forecast to optimize an intermediate result at the expense of the objective.
- **A2b · Exploration.** A hidden reversal during safe practice improved one learner's average on the varied maps while reducing reliable success. A follow-up reproduced all 13,312 histories with exact steering and a changed policy that deliberately took a detour on a specified turn. Test whether the agent can choose a useful experiment. The replay leaves the choice of turn on new maps open.
- **A3 · Required preparation.** Filing a record taught a useful routing decision. Check later performance before removing seemingly administrative work.
- **A4 · Bookbinding.** Expanding the menu, providing an early forecast and making preparation optional helped one planner and hurt another on the same jobs. Test which route each agent selects. Vary one feature at a time to identify its contribution.

In the separate F07 simulation (`research/field-notes/studies.md#f07`), an ordinary retry left 80 duplicates and 8 single results without proof. Binding each authorized request to one result let the agent verify a single draft in all 88 cases. Each approach used two calls and 36 communication tokens in total per case. Test late arrival as well as lost replies, and count the storage and coordination needed to support that guarantee.

---

The CAPE Principle for Agentic Systems · Rafael Caferati and CAPE contributors (2026). [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). `REFERENCE.md`. Selected sections with links adapted for standalone reading.
