"""Migrations apply to an empty database and leave no difference from the models."""

from pathlib import Path

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError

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


def test_transaction_hidden_is_not_nullable(tmp_path: Path) -> None:
    engine = make_engine(tmp_path / "test.db")
    upgrade_head(engine)
    columns = {c["name"]: c["nullable"] for c in inspect(engine).get_columns("transaction")}
    assert columns["hidden"] is False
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


def test_flag_is_unique_per_transaction_and_code_and_cascades(tmp_path: Path) -> None:
    engine = make_engine(tmp_path / "test.db")
    upgrade_head(engine)
    inspector = inspect(engine)
    uniques = inspector.get_unique_constraints("flag")
    assert {tuple(u["column_names"]) for u in uniques} == {("transaction_id", "code")}
    keys = inspector.get_foreign_keys("flag")
    assert [(k["referred_table"], k["options"].get("ondelete")) for k in keys] == [
        ("transaction", "CASCADE")
    ]
    columns = {c["name"]: c["nullable"] for c in inspector.get_columns("flag")}
    assert columns == {
        "id": False,
        "transaction_id": False,
        "code": False,
        "params": False,
        "created_at": False,
    }
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO category (id, name, name_key, colour_index, sort_order, is_other)"
                " VALUES (1, 'Other', 'other', 1, 1, 1)"
            )
        )
        connection.execute(
            text(
                "INSERT INTO import_batch (id, created_at, file_names, imported_count,"
                " duplicate_count) VALUES (1, '2026-11-01 00:00:00', '[]', 1, 0)"
            )
        )
        connection.execute(
            text(
                'INSERT INTO "transaction" (id, original_date, original_amount_minor,'
                " original_description, original_type, date, amount_minor, type, merchant,"
                " category_id, edited, categorised_by, reviewed, import_batch_id)"
                " SELECT 1, '2026-11-01', 100, 'X', 'purchase', '2026-11-01', 100, 'purchase',"
                " 'X', 1, 0, 'none', 0, 1"
            )
        )
        connection.execute(
            text(
                "INSERT INTO flag (transaction_id, code, params, created_at)"
                " VALUES (1, 'uncategorised', '{}', '2026-11-01 00:00:00')"
            )
        )
    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO flag (transaction_id, code, params, created_at)"
                " VALUES (1, 'uncategorised', '{}', '2026-11-01 00:00:00')"
            )
        )
    with engine.begin() as connection:
        connection.execute(text("DELETE FROM import_batch WHERE id = 1"))
        left = connection.execute(text("SELECT count(*) FROM flag")).scalar_one()
    assert left == 0
    engine.dispose()


def test_budget_is_one_per_category_positive_and_goes_with_its_category(tmp_path: Path) -> None:
    engine = make_engine(tmp_path / "test.db")
    upgrade_head(engine)
    inspector = inspect(engine)
    uniques = inspector.get_unique_constraints("budget")
    assert {tuple(u["column_names"]) for u in uniques} == {("category_id",)}
    keys = inspector.get_foreign_keys("budget")
    assert [(k["referred_table"], k["options"].get("ondelete")) for k in keys] == [
        ("category", "CASCADE")
    ]
    columns = {c["name"]: c["nullable"] for c in inspector.get_columns("budget")}
    assert columns == {"id": False, "category_id": False, "amount_minor": False}
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO category (id, name, name_key, colour_index, sort_order, is_other)"
                " VALUES (1, 'Other', 'other', 1, 1, 1)"
            )
        )
        connection.execute(text("INSERT INTO budget (category_id, amount_minor) VALUES (1, 5000)"))
    for bad in (
        "INSERT INTO budget (category_id, amount_minor) VALUES (1, 100)",  # a second budget
        "INSERT INTO budget (category_id, amount_minor) VALUES (2, 100)",  # no such category
    ):
        with pytest.raises(IntegrityError), engine.begin() as connection:
            connection.execute(text(bad))
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO category (id, name, name_key, colour_index, sort_order, is_other)"
                " VALUES (3, 'Fun', 'fun', 2, 2, 0)"
            )
        )
    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(text("INSERT INTO budget (category_id, amount_minor) VALUES (3, 0)"))
    with engine.begin() as connection:
        connection.execute(text("DELETE FROM category WHERE id = 1"))
        left = connection.execute(text("SELECT count(*) FROM budget")).scalar_one()
    assert left == 0
    engine.dispose()


def test_upgrade_head_can_run_twice(tmp_path: Path) -> None:
    engine = make_engine(tmp_path / "test.db")
    upgrade_head(engine)
    upgrade_head(engine)
    engine.dispose()
