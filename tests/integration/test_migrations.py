"""Migrations apply to an empty database and leave no difference from the models."""

from pathlib import Path

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import inspect

from spend_tracker.db.engine import make_engine
from spend_tracker.db.migrate import upgrade_head
from spend_tracker.db.models import Base


def test_upgrade_head_matches_the_models(tmp_path: Path) -> None:
    engine = make_engine(tmp_path / "test.db")
    upgrade_head(engine)
    with engine.connect() as connection:
        context = MigrationContext.configure(connection)
        assert compare_metadata(context, Base.metadata) == []
    engine.dispose()


def test_session_tables_have_their_cascade_and_indexes(tmp_path: Path) -> None:
    engine = make_engine(tmp_path / "test.db")
    upgrade_head(engine)
    inspector = inspect(engine)
    keys = inspector.get_foreign_keys("user_session")
    assert [(k["referred_table"], k["options"].get("ondelete")) for k in keys] == [
        ("account", "CASCADE")
    ]
    assert {tuple(u["column_names"]) for u in inspector.get_unique_constraints("user_session")} == {
        ("token_hash",)
    }
    attempt_indexes = inspector.get_indexes("login_attempt")
    assert [i["column_names"] for i in attempt_indexes] == [["attempted_at"]]
    engine.dispose()


def test_import_tables_have_their_keys_and_indexes(tmp_path: Path) -> None:
    engine = make_engine(tmp_path / "test.db")
    upgrade_head(engine)
    inspector = inspect(engine)
    keys = inspector.get_foreign_keys("transaction")
    assert {(k["referred_table"], k["options"].get("ondelete")) for k in keys} == {
        ("category", "RESTRICT"),
        ("import_batch", "CASCADE"),
    }
    assert {tuple(i["column_names"]) for i in inspector.get_indexes("transaction")} == {
        ("date",),
        ("merchant",),
        ("category_id", "date"),
        ("original_date", "original_amount_minor", "original_description"),
    }
    pending_indexes = inspector.get_indexes("pending_import")
    assert [i["column_names"] for i in pending_indexes] == [["expires_at"]]
    assert "import_batch" in inspector.get_table_names()
    engine.dispose()


def test_statement_layout_has_a_unique_signature_and_nullable_overrides(tmp_path: Path) -> None:
    engine = make_engine(tmp_path / "test.db")
    upgrade_head(engine)
    inspector = inspect(engine)
    uniques = inspector.get_unique_constraints("statement_layout")
    assert {tuple(u["column_names"]) for u in uniques} == {("signature",)}
    columns = {c["name"]: c["nullable"] for c in inspector.get_columns("statement_layout")}
    assert columns == {
        "id": False,
        "signature": False,
        "date_choice": True,
        "has_balance_column": True,
    }
    engine.dispose()


def test_learned_rule_has_a_unique_kind_and_value_and_restricts_category_deletes(
    tmp_path: Path,
) -> None:
    engine = make_engine(tmp_path / "test.db")
    upgrade_head(engine)
    inspector = inspect(engine)
    uniques = inspector.get_unique_constraints("learned_rule")
    assert {tuple(u["column_names"]) for u in uniques} == {("kind", "value")}
    keys = inspector.get_foreign_keys("learned_rule")
    assert [(k["referred_table"], k["options"].get("ondelete")) for k in keys] == [
        ("category", "RESTRICT")
    ]
    columns = {c["name"]: c["nullable"] for c in inspector.get_columns("learned_rule")}
    assert columns == {
        "id": False,
        "kind": False,
        "value": False,
        "category_id": False,
        "created_at": False,
    }
    engine.dispose()


def test_starter_rule_setting_is_keyed_by_the_rule_and_its_override_is_nullable(
    tmp_path: Path,
) -> None:
    engine = make_engine(tmp_path / "test.db")
    upgrade_head(engine)
    inspector = inspect(engine)
    assert inspector.get_pk_constraint("starter_rule_setting")["constrained_columns"] == [
        "rule_key"
    ]
    columns = {c["name"]: c["nullable"] for c in inspector.get_columns("starter_rule_setting")}
    assert columns == {"rule_key": False, "enabled": False, "category_id": True}
    keys = inspector.get_foreign_keys("starter_rule_setting")
    assert [(k["referred_table"], k["options"].get("ondelete")) for k in keys] == [
        ("category", "SET NULL")
    ]
    engine.dispose()


def test_merchant_alias_has_a_unique_source_key(tmp_path: Path) -> None:
    engine = make_engine(tmp_path / "test.db")
    upgrade_head(engine)
    inspector = inspect(engine)
    uniques = inspector.get_unique_constraints("merchant_alias")
    assert {tuple(u["column_names"]) for u in uniques} == {("source_key",)}
    columns = {c["name"]: c["nullable"] for c in inspector.get_columns("merchant_alias")}
    assert columns == {"id": False, "source_key": False, "target_name": False, "created_at": False}
    engine.dispose()


def test_upgrade_head_can_run_twice(tmp_path: Path) -> None:
    engine = make_engine(tmp_path / "test.db")
    upgrade_head(engine)
    upgrade_head(engine)
    engine.dispose()
