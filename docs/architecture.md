# Architecture

HiddenEdge separates candidate generation, learned ranking, causal event interpretation, and outcome analysis.

```mermaid
sequenceDiagram
    participant M as M1 stream
    participant G as Geometric generator
    participant R as V7 ranker
    participant F as Trendline-family manager
    participant E as Sequential event engine
    participant A as Audit log
    M->>G: Candles available at time t
    G->>R: Causal candidates and features
    R->>F: Ranked candidates
    F->>F: Merge extensions and near duplicates
    F->>E: Active families
    E->>A: Break, entry, invalidation, or rejection
```

## Components

1. **Geometric generator** — proposes lines from structural extrema using only information available at the current timestamp.
2. **Teacher selector** — ranks candidates using structured expert feedback.
3. **Family manager** — treats extensions of the same geometric idea as one evolving object.
4. **Sequential engine** — reads the session left to right and emits causal events.
5. **Outcome and exit modules** — are separate research layers and are not evidence that the detector is profitable.

## Causal guarantees

- No future candle is used to construct or score a candidate at its decision time.
- Entry is assigned to the first confirmed price break, not the visual endpoint of a completed line.
- Whole sessions are kept together during evaluation.
- Future data may be used only after an event to measure outcomes.

