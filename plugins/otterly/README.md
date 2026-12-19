# Otterly

Three small otter companions for your agent, in one plugin:

- **Otterly Lucky** (`$otterly:otterly-lucky`) — a deterministic daily
  fortune: BaZi (Four Pillars) × Western zodiac, steered by the Chinese
  almanac, with love/career/money/health lines, lucky color/item, and
  Lenormand/Tarot card draws. Same person, same day, same score.
- **Otterly Daily** (`$otterly:otterly-daily`) — plan one day on two
  lanes, what you do and what your AI does, protecting fixed blocks and
  rest; when plans change, only unstarted work is replanned, and what
  cannot fit is flagged instead of silently squeezed.
- **Otterly Health** (`$otterly:otterly-health`) — a body diary: today's
  body state from HRV, a transparent sleep score (duration 50 +
  regularity 30 + interruptions 20), a mood calendar, and a basic period
  countdown estimate.

## First safe prompt

```text
Use $otterly:otterly-health to score a demo night: 7.5 hours,
regularity 80, 1 interruption. Label it demo data.
```

Or ask for today's fortune (it will ask for a birth date first), or hand
it today's tasks and let it build the two-lane plan.

## Prerequisites

None. No account, no API key, no hosted service. The two bundled Python
scripts (`sleep_score.py`, `validate_plan.py`) use only the standard
library and run locally.

## Permissions and data boundaries

- The plugin is three instruction skills plus two local, standard-library
  Python scripts. It reads nothing from disk except what the agent passes
  to those scripts, writes nothing, and makes no network calls.
- **Birth details** (Otterly Lucky) and **health numbers** (Otterly
  Health: HRV, sleep, mood, cycle dates) are whatever the user chooses to
  say in their own agent conversation. The skills instruct the agent to
  keep them in the user's own space, never upload them, and not repeat
  someone else's details back unnecessarily.
- Nothing is sent to the plugin author or any third party. There is no
  telemetry, tracking, or analytics.

## Authentication

None. There is nothing to sign in to.

## Failure behavior

- Missing birth time or birthplace: Lucky casts three pillars and says so
  plainly; it never invents a birth time or place.
- Missing health numbers: Health asks, or uses clearly labelled demo
  data. Period and ovulation figures are always labelled estimates.
- A day that cannot fit: Daily says so and shows what must move, instead
  of producing an impossible plan.
- Otterly Health is a diary/self-observation aid, not real-time
  monitoring and not a medical device; it gives no diagnosis or
  treatment advice. Fortune readings are for reflection and fun, not
  financial, medical, or legal advice.

## License

MIT for code and text (see `LICENSE`). The otter artwork in
`assets/icon.jpg` is © the author, included for display in this plugin
only; see `ASSETS.md`.
