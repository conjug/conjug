from typing import cast

from sqlalchemy import BigInteger, CheckConstraint, Table
from sqlalchemy.schema import DefaultClause
from sqlalchemy.sql.schema import ScalarElementColumnDefault

from conjug_api.modules.gamification.models import PlayerScore


def test_player_score_uses_expected_table_and_constraints() -> None:
    score_table = cast(Table, PlayerScore.__table__)
    checks = {
        constraint.name
        for constraint in score_table.constraints
        if isinstance(constraint, CheckConstraint)
    }
    account_foreign_key = next(iter(score_table.c.account_id.foreign_keys))

    assert score_table.name == "gamification_scores"
    assert score_table.c.account_id.primary_key is True
    assert isinstance(score_table.c.lifetime_xp.type, BigInteger)
    assert checks == {"ck_gamification_scores_lifetime_xp_nonnegative"}
    assert account_foreign_key.ondelete == "CASCADE"


def test_player_score_defaults_to_zero_lifetime_xp() -> None:
    score_table = cast(Table, PlayerScore.__table__)
    application_default = score_table.c.lifetime_xp.default
    database_default = score_table.c.lifetime_xp.server_default

    assert isinstance(application_default, ScalarElementColumnDefault)
    assert application_default.arg == 0
    assert isinstance(database_default, DefaultClause)
    assert str(database_default.arg) == "0"
