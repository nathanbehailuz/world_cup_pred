# World Cup match prediction

The predictor targets the regulation result of each match.

## Language

**Regulation score**:
The goals each team scored through 90 minutes, including stoppage time. Extra time and penalty shootouts are excluded.
_Avoid_: Final score

**Regulation result**:
A team win or a **Draw** determined by the **Regulation score**. This is the prediction target for both group and knockout matches.
_Avoid_: Match outcome, advancement

**Verified regulation result**:
A **Regulation result** established by reliable match records or competition rules. A single-match World Cup knockout that reaches extra time establishes a **Draw** even when the exact **Regulation score** is unknown.
_Avoid_: Assumed result

**Result provenance**:
The evidence supporting a **Regulation result**, including its source and whether it was recorded directly, reconstructed, established by competition rules or left unresolved.
_Avoid_: Confidence

**Draw**:
A level **Regulation score**, even if one team later wins in extra time or on penalties.
_Avoid_: Tie

**On-field score**:
The goals each team scored during regulation and any extra time. Penalty shootout kicks are excluded.
_Avoid_: Regulation score when extra time was played

**Final result**:
The winner after all deciders, including a penalty shootout, or a level finish when the rules permit one.
_Avoid_: Advancement (the final and third-place match also have winners)

**Pending outcome**:
A completed match for which the result being reported is still unverified.
_Avoid_: Draw, unplayed match
