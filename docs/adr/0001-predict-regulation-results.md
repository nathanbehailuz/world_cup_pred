# Predict regulation results in v2

V2 predicts the result through 90 minutes plus stoppage time in every stage, so a match decided in extra time or on penalties counts as a draw under standard single-match rules. The existing historical scores include extra time, so v2 will seek supplementary evidence, exclude unverified regulation results from training and evaluation, and report lost coverage. Elo and form will use verified regulation data only.

## Consequences

Preserve the v1 model and methodology as the final-result baseline before rebuilding features or retraining. Its published metrics measure a different target and cannot establish whether v2 improved regulation predictions.

Freeze v1 as an independently runnable snapshot and store v2 separately. Compare both on identical verified fixtures with regulation labels and compatible prediction cutoffs.

Record result provenance. A verified result supports labels, Elo and form points even when the exact score is unknown. Goal totals and goal differences require a verified regulation score. Confirmed participation establishes rest dates even when the result is unresolved.
