# Exit-management research

Exit management is deliberately separated from trendline detection.

## Causal actions

The research interface supports actions such as `HOLD`, `MOVE_TO_BE`, and `CLOSE`. Any action must use only information available at that minute.

Current experiments include:

- original structural stop;
- mandatory break-even protection after reaching 3R;
- MA200-relative state;
- M5 displacement bands based on historical p90/p95 distances;
- time-of-session controls;
- adverse reversal or opposing-setup invalidation.

Percentile bands describe historical displacement from the MA200; they are not guaranteed targets. Future prices are used only to create outcome labels or compare exit policies after an entry has already been fixed.

## Leakage controls

- Exit features stop at decision time.
- Maximum favorable excursion is an outcome, never an input.
- Entry detection and exit evaluation are stored separately.
- A strong detector score must not be interpreted as evidence for an exit policy.

This module remains research work and is outside the central public portfolio claim.

