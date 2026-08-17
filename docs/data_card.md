# Data card

## Private source material

The private research workspace uses one-minute OHLC histories, the canonical MA200/tricolor representation, structured expert labels, and human corrections. Existing time offsets and canonical chart alignment are treated as ground truth.

## V7 learning unit

A row represents a geometric trendline candidate available at a specific causal time. Features describe its angle, span, anchors, distance from the MA200, break geometry, recent directional efficiency, and related structural context. The target records whether the expert accepted the candidate or a sufficiently close equivalent.

## Evaluation groups

Rows from the same market session remain together. V7 uses leave-one-session-out evaluation across 45 reviewed sessions. July 2023 was later opened once as a frozen out-of-sample human audit.

## Risks and limitations

- Expert labels are subjective and may contain borderline cases.
- Candidate generation can miss a valid line before the ranker sees it.
- Neighboring candidates are correlated.
- Volatility, ranges, news days, and short sessions can change behavior.
- Detector agreement is not a profitability estimate.

## Public-package exclusions

The public repository must not include raw market history, private account trades, proprietary chart collections, expert-feedback CSV files, local paths, or serialized models. Reproduction therefore requires users to supply compatible local data.

