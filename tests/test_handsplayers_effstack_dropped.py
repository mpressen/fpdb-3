"""A database created before HandsPlayers.effStack was dropped still stores hands.

The column was NOT NULL without a default, so an older database that kept it
would refuse every HandsPlayers row the importer now writes. The migration run
on connect drops it, with the index SQLite would not drop it through.
"""

from __future__ import annotations

import pytest

from fpdb_3_legacy.Database import Database
from fpdb_3_legacy.Importer import Importer
from tests.helpers import analytics_golden as golden

# A real Winamax hand, names and hand number changed.
HAND = """Winamax Poker - ESCAPE "Colorado" - HandId: #20000000-2-1700000000 - Holdem no limit (0.01€/0.02€) - 2026/12/04 10:12:27 UTC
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


def _give_back_the_old_column(db: Database) -> None:
    """Rebuild HandsPlayers as older code created it: effStack NOT NULL, indexed."""
    cursor = db.get_cursor()
    cursor.execute("SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'HandsPlayers'")
    create = cursor.fetchone()[0]
    start_cash = create.index("startCash")
    after_start_cash = create.index(",", start_cash) + 1
    old_create = create[:after_start_cash] + " effStack BIGINT NOT NULL," + create[after_start_cash:]
    cursor.execute("DROP TABLE HandsPlayers")
    cursor.execute(old_create)
    cursor.execute("CREATE INDEX eff_stack_idx ON HandsPlayers (effStack)")
    db.commit()


def test_an_older_database_loses_effstack_and_stores_hands_again(tmp_path) -> None:
    config = golden.build_config(tmp_path)
    db = Database(config)
    db.recreate_tables()
    if db.backend != Database.SQLITE:
        pytest.skip("the old table is rebuilt from SQLite's schema")
    _give_back_the_old_column(db)

    db.ensure_feature_tables()

    cursor = db.get_cursor()
    cursor.execute("PRAGMA table_info(HandsPlayers)")
    assert "effStack" not in {row[1] for row in cursor.fetchall()}
    cursor.execute("SELECT name FROM sqlite_master WHERE type = 'index' AND name = 'eff_stack_idx'")
    assert cursor.fetchone() is None

    path = tmp_path / "hand.txt"
    path.write_text(HAND, encoding="utf-8")
    importer = Importer(caller=None, settings={"testData": False, "threads": 1}, config=config, sql=None)
    importer.database = db
    importer.addImportFile(str(path), "Winamax")
    importer.runImport()

    cursor.execute("SELECT P.name, HP.startCash FROM HandsPlayers HP JOIN Players P ON P.id = HP.playerId")
    assert dict(cursor.fetchall()) == {
        "Player1": 160,
        "Player2": 200,
        "Hero": 47,
        "Player4": 251,
        "Player5": 200,
        "Player6": 63,
    }
    db.disconnect()
