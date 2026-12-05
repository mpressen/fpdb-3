"""The stored effective stack is measured on the stacks the hand started with.

Effective stack = min(own stack, deepest opponent's stack), at the start of the
hand. The stacks the parser leaves in ``hand.stacks`` once the betting is in
are lower by what each player put in, so they are not the ones to measure.
"""

from __future__ import annotations

from fpdb_3_legacy.Configuration import Config
from fpdb_3_legacy.DerivedStats import DerivedStats
from fpdb_3_legacy.WinamaxToFpdb import Winamax

# A real Winamax hand, names and hand number changed. Hero opens to 0.06€ with
# 0.47€ and folds to the 3-bet: he plays the hand 0.47€ deep, not with the
# 0.41€ he has left at the end.
OPEN_THEN_FOLD_TO_A_3BET = """Winamax Poker - ESCAPE "Colorado" - HandId: #20000000-2-1700000000 - Holdem no limit (0.01€/0.02€) - 2026/12/04 10:12:27 UTC
Table: 'Colorado' 6-max (real money) Seat #6 is the button
Seat 1: Player1 (1.60€)
Seat 2: Player2 (2€)
Seat 3: Hero (0.47€)
Seat 4: Player4 (2.51€)
Seat 5: Player5 (2€)
Seat 6: Player6 (0.63€)
*** ANTE/BLINDS ***
Player1 posts small blind 0.01€
Player2 posts big blind 0.02€
Dealt to Hero [Tc Ts]
*** PRE-FLOP ***
Hero raises 0.04€ to 0.06€
Player4 folds
Player5 folds
Player6 folds
Player1 raises 0.14€ to 0.20€
Player2 folds
Hero folds
Player1 collected 0.28€ from pot
*** SUMMARY ***
Total pot 0.28€ | No rake
Seat 1: Player1 (small blind) won 0.28€
"""


def test_effective_stack_uses_the_starting_stacks(tmp_path) -> None:
    path = tmp_path / "hand.txt"
    path.write_text(OPEN_THEN_FOLD_TO_A_3BET, encoding="utf-8")
    hands = Winamax(config=Config(file="HUD_config.xml"), in_path=str(path), autostart=True).getProcessedHands()
    assert len(hands) == 1
    stats = DerivedStats()
    stats.getStats(hands[0])

    # min(own starting stack, deepest opponent's): Player4's 2.51€ is covered
    # by nobody, so he plays 2€ deep.
    assert {p: row["effStack"] for p, row in stats.handsplayers.items()} == {
        "Player1": 160,
        "Player2": 200,
        "Hero": 47,
        "Player4": 200,
        "Player5": 200,
        "Player6": 63,
    }
