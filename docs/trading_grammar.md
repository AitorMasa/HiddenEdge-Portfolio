# HiddenEdge: Causal Grammar Taught by the Expert

This document preserves the interpretation explained during human review. It is not yet a set of trainable variables: it is the specification that must guide labeling, the causal reader, and walk-forward testing. The existing offsets and `dataset_png_tricolor` are canonical references and are not recalculated.

## Fundamental Rules

- The system operates on M1 and reads the chart from left to right without using future candles.
- The next candle is considered random: appearance or bias alone is not an entry signal.
- Do not buy below the MA200 or sell above the MA200.
- BUY: upward breakout of a valid descending trendline, with permitted formation and context.
- SELL: downward breakout of a valid ascending trendline, with permitted formation and context.
- Canonical angles: ascending trendline 10–35°; descending trendline 325–350°.
- The anchor points and active trendline must remain on the correct side of the MA200 from formation until breakout. After the breakout, the trendline is considered consumed: its imaginary extension no longer participates in this filter.
- Greater length and more distributed contacts generally add reliability, but short trendlines can be valid triggers within an already contextualized continuation.

## Geometry

- A trendline does not need to pass exactly through every tick: it represents a narrow diagonal interaction zone. Nearby contacts and small penetrations are tolerated.
- There are clean lines supported by clear extremes and noisy lines passing through the area of greatest price interaction.
- An isolated first point does not constitute a trendline. The structure exists only when later development makes it causally recognizable.
- A trendline is extended leftward to the previous structural extreme belonging to the same diagonal zone. This extension can turn an apparent breakout into a simple contact; if price never crosses the correctly extended line, no trade exists.
- A geometric family remains alive while new compatible extremes appear: the initial line can shift or extend to include those points. A separate trendline is not created for every update of the same structure.
- Two parallel lines can be valid representations of the same diagonal zone. Priority goes to the one with more structural contacts and a longer span, without treating the other as a new trade.
- Several trendlines of different lengths and directions may coexist. They must be ordered by the time their formation becomes complete and by their breakout, not by the first point visible on the chart.
- In the visual representation, however, numbering is assigned by the first anchor point of each trendline: the one beginning farther left receives the lower number. Operational chronology is still determined by breakouts, not by that numbering.
- A flat pattern/range is a valid exception: directional bias may be anticipated, but an entry exists only after the range breaks.

## Zones and Cancellation

- Horizontal lines may represent a protected zone, cancellation level, accumulation/range, or neutral zone.
- A single crossing does not necessarily cancel a zone. A false breakout that is quickly reclaimed may strengthen the opposite scenario.
- A previous structure is fully cancelled when a valid opposing setup appears: a trendline with permitted geometry, on the correct side of the MA200, followed by a breakout of that trendline and a break/reclaim of the corresponding structural zone.
- A no-man's-land may exist between two opposing validation zones: no new direction is opened there based only on intuition.
- Distinguish probable direction from an available trade: price may continue falling or rising, but without a valid trigger there is no new entry.

## Causal States

General sequence:

`empty → recognizable structure → waiting → breakout → entry → confirmation/failure → neutral → cancellation/reversal`

- An opposing breakout may mean only exit/alert, not necessarily an entry in the opposite direction.
- Entry time is the first causally confirmed crossing of price through the trendline, not the final endpoint later used to draw or extend the line.
- Possible transition: `SELL → neutral → BUY` or `BUY → neutral → SELL`.
- A direct reversal may also occur if the opposing setup was already formed and its breakout completes the rules: `active BUY → break prepared bearish trendline → close BUY and activate SELL`.
- An opposing trendline formed before the trigger has contextual priority over one improvised afterward. If a false BUY appears while a SELL trendline is already prepared, loss of the MA200 invalidates the long and the bearish breakout permits a direct reversal.
- Context is incorporated only when confirmed in real time. A zone of highs, an out-and-back pattern, or a shakeout cannot be used before price completes the structure that makes it recognizable; they are never reinterpreted retroactively.
- An early trade and a confirmed trade are distinct variants: confirmation improves evidence but may miss the move. They must be evaluated separately.

### Range / Whipsaw State

- A trendline may be geometrically correct and still produce a failed breakout. Geometry and permission to trade again are separate decisions.
- A failure is recognized causally when, after the breakout, sufficient continuation does not appear and price quickly reclaims the trendline, the MA200, or the zone that justified the entry.
- Failures are counted by trendline families, not by each nearly identical variant of the same line.
- Two failures from the same family cancel further attempts from that family. Three confirmed breakout failures during a session activate `RANGE_LOCK`: no more trades are opened that day.
- Under `RANGE_LOCK`, the reader may continue drawing structures as context but cannot execute them.
- Supporting evidence includes a flat MA200, repeated MA200 crossings, low directional efficiency, rapid BUY/SELL alternation, and vertical expansions that immediately return to the range.
- None of those signals alone is enough to declare a range; the lock is based primarily on breakout failures that have already occurred, avoiding future information.

## Operating Schedule in the Canonical Scale

- The existing canonical session and offsets remain unchanged.
- From 10:00 to 00:00: context only. Significant swings in this interval may originate a long trendline that breaks later, but no trades are opened here.
- A trendline formed partially or entirely during the context interval may remain prepared and trigger a trade if its causal breakout occurs between 00:00 and 05:30. The window restricts execution; it does not erase useful earlier geometry.
- From 00:00 to 05:30: window for detecting breakouts, drawing executable trendlines, and opening trades.
- From 05:30 to 07:30: management and closing only for a trade already open. No new trendlines or entries are generated.
- From 07:30 to 10:00: outside the operating system.
- Only one trade may be open at a time. Other breakouts may be retained as context but do not become new trades until the current one ends.
- Sessions with Federal Reserve interest-rate decisions are marked as a special calendar regime and excluded from the normal operating policy. Previous geometry may be retained for study, but no new trades are opened near the announcement and those sessions are not used to measure ordinary system behavior.
- Early-close sessions are also a special regime: their geometry is retained, but late entries are especially restricted and they are not directly compared with full sessions.

## Observed Cases

- Multiple continuation entries within the same regime: each broken trendline is an independent event, although the manager may later treat them as additions.
- Two-boundary wedge: a reclaimed base preserves the structure and an opposing trendline acts as the trigger.
- Breaking a daily low/high by a few ticks and quickly reclaiming it: warning of failed continuation; it does not automatically create an opposing trade.
- Breaking the daily low and reclaiming it with a clear V shape provides strong rejection evidence, but it does not authorize a BUY by itself: a causal structure must form afterward and its trendline must break.
- After a decline and under bearish context, an isolated BUY trendline supported by noise is rejected. A recognizable reversal pattern must first appear during the operating interval, allowing a trendline to be drawn across its highs; without that formation it is considered a bullish bait.
- Lows that stop progressing during a SELL: warning; a BUY requires its own trigger and context.
- After a favorable expansion, returning to the breakout base may justify break-even or a small loss. This is a management rule, not a geometric-detection rule.
- After capturing an extensive expansion, an opposing pattern near the end of the window may be geometrically valid without deserving a new trade. Therefore, `valid geometry`, `useful context`, and `entry permission` are kept separate.
- Structural sweep sequence: breaking a zone of highs may activate buys and place their stops below the relevant low; subsequently sweeping that low may attract sells and place their stops above the latest high. If price reclaims and exceeds that high, the second shakeout invalidates the short. This reading is enabled event by event, never by anticipating the entire outcome.
- In a volatile range, successive entries are not forced. If there is no clean trendline and unambiguous breakout, the situation is retained as context or omitted; a valid trendline in that regime requires especially fast management when price reclaims the line or the MA200.
- The numerical angle depends on time and price normalization. If a line visually exceeds the taught range even though its calculated angle complies, it is labeled as a calibration failure and is not forcibly accepted.

## Model Separation

1. Geometric generator: proposes possible trendlines and zones.
2. Expert ranker: orders proposals by similarity to human corrections.
3. Causal reader: maintains structures and states candle by candle.
4. Outcome engine: calculates structural stop, MAE/MFE, movement in R, and time until the end of the day.
5. Decision/management model: enter early, wait, do not trade, hold, move to break-even, cancel, or reverse.

Human explanations inform this grammar and the design of new labels. They become part of statistical learning only when stored as structured trendlines, zones, relationships, states, or decisions.
