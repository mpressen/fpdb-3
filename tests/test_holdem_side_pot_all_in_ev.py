"""Hold'em all-in EV: the main pot and each side pot evaluated apart (#836).

A short stack all-in can only win what each opponent matched of its stake.
Each pot is evaluated among the players who can win it, with the board of the
street its money went in. The hands are PokerStars hands, parsed and derived.
"""

from __future__ import annotations

from decimal import Decimal
from types import SimpleNamespace

import pytest

import fpdb_3_legacy.equity as equity_module
from fpdb_3_legacy import derived_stats_allin
from fpdb_3_legacy.DerivedStats import DerivedStats
from fpdb_3_legacy.import_prefetch import _PlaceholderIds

pytestmark = pytest.mark.skipif(equity_module.load_poker_eval() is None, reason="pypoker-eval is not installed")

# Stakes $10 / $100 / $100, all in on the river, no rake: Short's aces win the
# $30 main pot, Bob's kings the $180 side pot.
THREE_WAY_RIVER_ALL_IN_WITH_A_SIDE_POT = """PokerStars Hand #250000000001:  Hold'em No Limit ($1/$2 USD) - 2024/07/14 20:38:43 CET [2024/07/14 14:38:43 ET]
Table 'Sidepot' 6-max Seat #3 is the button
Seat 1: Short ($10 in chips)
Seat 2: Bob ($100 in chips)
Seat 3: Carol ($100 in chips)
Short: posts small blind $1
Bob: posts big blind $2
*** HOLE CARDS ***
Carol: calls $2
Short: calls $1
Bob: checks
*** FLOP *** [2c 7d 9h]
Short: checks
Bob: checks
Carol: checks
*** TURN *** [2c 7d 9h] [Js]
Short: checks
Bob: checks
Carol: checks
*** RIVER *** [2c 7d 9h Js] [3s]
Short: bets $8 and is all-in
Bob: raises $90 to $98 and is all-in
Carol: calls $98 and is all-in
*** SHOW DOWN ***
Bob: shows [Kd Kh] (a pair of Kings)
Carol: shows [Qc Qd] (a pair of Queens)
Bob collected $180 from side pot
Short: shows [As Ah] (a pair of Aces)
Short collected $30 from main pot
*** SUMMARY ***
Total pot $210 Main pot $30. Side pot $180. | Rake $0
Board [2c 7d 9h Js 3s]
Seat 1: Short (small blind) showed [As Ah] and won ($30) with a pair of Aces
Seat 2: Bob (big blind) showed [Kd Kh] and won ($180) with a pair of Kings
Seat 3: Carol (button) showed [Qc Qd] and lost with a pair of Queens



"""

# Short is all-in on the flop; Bob and Carol play on and get all in on the turn.
# The main pot is decided on the flop, the side pot on the turn.
SHORT_ALL_IN_ON_THE_FLOP_SIDE_POT_ON_THE_TURN = """PokerStars Hand #250000000002:  Hold'em No Limit ($1/$2 USD) - 2024/07/14 20:40:43 CET [2024/07/14 14:40:43 ET]
Table 'Sidepot' 6-max Seat #3 is the button
Seat 1: Short ($10 in chips)
Seat 2: Bob ($100 in chips)
Seat 3: Carol ($100 in chips)
Short: posts small blind $1
Bob: posts big blind $2
*** HOLE CARDS ***
Carol: calls $2
Short: calls $1
Bob: checks
*** FLOP *** [2c 7d 9h]
Short: bets $8 and is all-in
Bob: calls $8
Carol: calls $8
*** TURN *** [2c 7d 9h] [Js]
Bob: bets $90 and is all-in
Carol: calls $90 and is all-in
*** RIVER *** [2c 7d 9h Js] [3s]
*** SHOW DOWN ***
Bob: shows [Kd Kh] (a pair of Kings)
Carol: shows [Qc Qd] (a pair of Queens)
Bob collected $180 from side pot
Short: shows [As Ah] (a pair of Aces)
Short collected $30 from main pot
*** SUMMARY ***
Total pot $210 Main pot $30. Side pot $180. | Rake $0
Board [2c 7d 9h Js 3s]
Seat 1: Short (small blind) showed [As Ah] and won ($30) with a pair of Aces
Seat 2: Bob (big blind) showed [Kd Kh] and won ($180) with a pair of Kings
Seat 3: Carol (button) showed [Qc Qd] and lost with a pair of Queens



"""

# Heads up, a single pot: the EV is the equity of the whole net pot.
HEADS_UP_FLOP_ALL_IN = """PokerStars Hand #250000000003:  Hold'em No Limit ($1/$2 USD) - 2024/07/14 20:42:43 CET [2024/07/14 14:42:43 ET]
Table 'Sidepot' 6-max Seat #1 is the button
Seat 1: Alice ($100 in chips)
Seat 2: Bob ($150 in chips)
Alice: posts small blind $1
Bob: posts big blind $2
*** HOLE CARDS ***
Alice: calls $1
Bob: checks
*** FLOP *** [2c 7d 9h]
Bob: bets $98 and is all-in
Alice: calls $98 and is all-in
*** TURN *** [2c 7d 9h] [Js]
*** RIVER *** [2c 7d 9h Js] [3s]
*** SHOW DOWN ***
Bob: shows [Kd Kh] (a pair of Kings)
Alice: shows [As Ah] (a pair of Aces)
Alice collected $197 from pot
*** SUMMARY ***
Total pot $200 | Rake $3
Board [2c 7d 9h Js 3s]
Seat 1: Alice (button) (small blind) showed [As Ah] and won ($197) with a pair of Aces
Seat 2: Bob (big blind) showed [Kd Kh] and lost with a pair of Kings



"""


# Winamax writes no "Uncalled bet returned" line: Villain's unmatched 2.30€
# stays in the pot as a side pot only he can win. The 0.10€ rake comes off the
# 1€ main pot alone: Hero collects 0.90€.
WINAMAX_UNCALLED_BET_LEFT_IN_THE_POT = """Winamax Poker - ESCAPE "Colorado" - HandId: #20000000-1-1700000000 - Holdem no limit (0.01€/0.02€) - 2026/12/01 16:32:04 UTC
Table: 'Colorado' 6-max (real money) Seat #6 is the button
Seat 1: Villain (2.80€)
Seat 2: Hero (0.50€)
Seat 3: Player3 (1.98€)
Seat 4: Player4 (2.03€)
Seat 5: Player5 (2€)
Seat 6: Player6 (1.19€)
*** ANTE/BLINDS ***
Villain posts small blind 0.01€
Hero posts big blind 0.02€
Dealt to Hero [Qh Qs]
*** PRE-FLOP ***
Player3 folds
Player4 folds
Player5 folds
Player6 folds
Villain raises 2.78€ to 2.80€ and is all-in
Hero calls 0.48€ and is all-in
*** FLOP *** [Kh 6s 4h]
*** TURN *** [Kh 6s 4h][5c]
*** RIVER *** [Kh 6s 4h 5c][2d]
*** SHOW DOWN ***
Villain shows [7c 7s] (One pair : 7)
Hero shows [Qh Qs] (One pair : Queens)
Hero collected 0.90€ from main pot
Villain collected 2.30€ from side pot 1
*** SUMMARY ***
Total pot 3.20€ | Rake 0.10€
Board: [Kh 6s 4h 5c 2d]
Seat 1: Villain (small blind) showed [7c 7s] and won 2.30€ with One pair : 7
Seat 2: Hero (big blind) showed [Qh Qs] and won 0.90€ with One pair : Queens



"""


def _derive(tmp_path, text: str, site: str = "PokerStars"):
    from fpdb_3_legacy.Configuration import Config
    from fpdb_3_legacy.PokerStarsToFpdb import PokerStars
    from fpdb_3_legacy.WinamaxToFpdb import Winamax

    path = tmp_path / "hand.txt"
    path.write_text(text, encoding="utf-8")
    parser_class = {"PokerStars": PokerStars, "Winamax": Winamax}[site]
    parser = parser_class(config=Config(file="HUD_config.xml"), in_path=str(path), autostart=True)
    hands = parser.getProcessedHands()
    assert len(hands) == 1
    hand = hands[0]
    hand.prepInsert(_PlaceholderIds())
    hand.assembleHand()
    return hand


def _record_equity_calls(monkeypatch) -> list[tuple]:
    calls: list[tuple] = []
    real = derived_stats_allin.calculate_equity

    def recording(game, pockets, board, **kwargs):
        result = real(game, pockets, board, **kwargs)
        calls.append((pockets, list(board), kwargs.get("dead"), [player.equity for player in result.players]))
        return result

    monkeypatch.setattr(derived_stats_allin, "calculate_equity", recording)
    return calls


def test_short_stack_with_the_best_hand_wins_only_the_main_pot(tmp_path, monkeypatch) -> None:
    calls = _record_equity_calls(monkeypatch)

    hand = _derive(tmp_path, THREE_WAY_RIVER_ALL_IN_WITH_A_SIDE_POT)

    board = ["2c", "7d", "9h", "Js", "3s"]
    assert calls == [
        ([["As", "Ah"], ["Kd", "Kh"], ["Qc", "Qd"]], board, [], [1, 0, 0]),
        # Short's aces cannot win the side pot, and are no longer in the deck.
        ([["Kd", "Kh"], ["Qc", "Qd"]], board, ["As", "Ah"], [1, 0]),
    ]
    ev = {name: hand.handsplayers[name]["allInEV"] for name in ("Short", "Bob", "Carol")}
    # The $30 main pot for $10, not the whole $210 pot; the $180 side pot for $100.
    assert ev == {"Short": 2000, "Bob": 8000, "Carol": -10000}
    # The EV of a river all-in is the result (both in cents).
    assert {name: hand.handsplayers[name]["totalProfit"] for name in ev} == ev


def test_side_pot_of_a_later_all_in_keeps_the_main_pot_on_the_earlier_street(tmp_path, monkeypatch) -> None:
    calls = _record_equity_calls(monkeypatch)

    hand = _derive(tmp_path, SHORT_ALL_IN_ON_THE_FLOP_SIDE_POT_ON_THE_TURN)

    assert len(calls) == 2
    main_call, side_call = calls[0], calls[1]
    # The main pot with the flop Short went all-in on, the side pot with the turn.
    assert main_call[:3] == ([["As", "Ah"], ["Kd", "Kh"], ["Qc", "Qd"]], ["2c", "7d", "9h"], [])
    # Short's aces are dead for the side pot: the queens have 2 outs among 42 rivers.
    assert side_call[:3] == ([["Kd", "Kh"], ["Qc", "Qd"]], ["2c", "7d", "9h", "Js"], ["As", "Ah"])
    main_equity, side_equity = main_call[3], side_call[3]
    # poker-eval's equity is in thousandths: 40/42 and 2/42 (42/44 and 2/44, 0.954
    # and 0.045, with the aces still in the deck).
    assert side_equity == [Decimal("0.952"), Decimal("0.047")]
    main, side = Decimal(30), Decimal(180)
    expected = {
        "Short": main_equity[0] * main - 10,
        "Bob": main_equity[1] * main + side_equity[0] * side - 100,
        "Carol": main_equity[2] * main + side_equity[1] * side - 100,
    }
    for name, profit in expected.items():
        assert hand.handsplayers[name]["allInEV"] == int(100 * profit)
        assert hand.handsplayers[name]["allInEVCalculated"] is True
    # Short's flop equity is far from the river result, and only the main pot.
    assert 0 < hand.handsplayers["Short"]["allInEV"] < 2000


def test_single_pot_all_in_ev_is_the_equity_of_the_whole_net_pot(tmp_path, monkeypatch) -> None:
    calls = _record_equity_calls(monkeypatch)

    hand = _derive(tmp_path, HEADS_UP_FLOP_ALL_IN)

    assert len(calls) == 1
    assert calls[0][:3] == ([["As", "Ah"], ["Kd", "Kh"]], ["2c", "7d", "9h"], [])
    alice_equity, bob_equity = calls[0][3]
    assert hand.handsplayers["Alice"]["allInEV"] == int(100 * (alice_equity * 197 - 100))
    assert hand.handsplayers["Bob"]["allInEV"] == int(100 * (bob_equity * 197 - 100))


def test_antes_and_room_money_go_to_the_main_pot() -> None:
    # Matched bets of $10 / $100 / $100, plus Bob's $2 big-blind ante and a $3
    # splash: the main pot is $35, which Short's aces win on the river.
    stats = DerivedStats()
    stats.handsplayers = {name: {"sawShowdown": True, "wentAllIn": True} for name in ("Short", "Bob", "Carol")}
    hand = SimpleNamespace(
        handid="ante-side-pot",
        gametype={"base": "hold", "category": "holdem"},
        totalpot=Decimal(215),
        rake=Decimal(0),
        pot=SimpleNamespace(
            committed={"Short": Decimal(10), "Bob": Decimal(100), "Carol": Decimal(100)},
            common={"Short": Decimal(0), "Bob": Decimal(2), "Carol": Decimal(0)},
            stp=Decimal(3),
        ),
        actions={
            "RIVER": [
                ("Short", "bets", Decimal(8), True),
                ("Bob", "raises", Decimal(90), Decimal(98), Decimal(0), True),
                ("Carol", "calls", Decimal(98), True),
            ],
        },
    )

    stats.getAllInEV(
        hand,
        "holdem",
        ["Short", "Bob", "Carol"],
        {"RIVER": {"allin": True, "board": [["2c", "7d", "9h", "Js", "3s"]]}},
        {
            "Short": {"hole": ["As", "Ah"]},
            "Bob": {"hole": ["Kd", "Kh"]},
            "Carol": {"hole": ["Qc", "Qd"]},
        },
    )

    ev = {name: row["allInEV"] for name, row in stats.handsplayers.items()}
    assert ev == {"Short": 2500, "Bob": 7800, "Carol": -10000}


def test_uncalled_bet_left_in_the_pot_is_not_raked(tmp_path, monkeypatch) -> None:
    calls = _record_equity_calls(monkeypatch)

    hand = _derive(tmp_path, WINAMAX_UNCALLED_BET_LEFT_IN_THE_POT, site="Winamax")

    assert len(calls) == 1
    assert calls[0][:3] == ([["7c", "7s"], ["Qh", "Qs"]], [], [])
    villain_equity, hero_equity = calls[0][3]
    # The whole rake comes off the 1€ main pot; Villain's 2.30€ goes back to him.
    assert hand.handsplayers["Hero"]["allInEV"] == int(100 * (hero_equity * Decimal("0.90") - Decimal("0.50")))
    assert hand.handsplayers["Villain"]["allInEV"] == int(
        100 * (villain_equity * Decimal("0.90") + Decimal("2.30") - Decimal("2.80"))
    )
    # QQ is 81% against 77: +0.22€, where raking the unmatched 2.30€ gave +0.28€.
    assert hand.handsplayers["Hero"]["allInEV"] == 22
