"""The dismissed-recommendation repository against a real migrated SQLite database."""

from spend_tracker.db.repositories import dismissals
from spend_tracker.services.session import Session


def test_there_are_no_dismissals_to_begin_with(db_session: Session) -> None:
    assert dismissals.all_dismissals(db_session) == {}


def test_upsert_adds_and_then_replaces_the_amount(db_session: Session) -> None:
    dismissals.upsert(db_session, "subscriptions", "EXAMPLE STREAM", 1399)
    dismissals.upsert(db_session, "subscriptions", "EXAMPLE STREAM", 1499)
    db_session.commit()
    assert dismissals.all_dismissals(db_session) == {("subscriptions", "EXAMPLE STREAM"): 1499}


def test_the_same_key_under_two_kinds_is_two_dismissals(db_session: Session) -> None:
    dismissals.upsert(db_session, "subscriptions", "EXAMPLE STREAM", 1399)
    dismissals.upsert(db_session, "price_rise", "EXAMPLE STREAM", 2400)
    db_session.commit()
    assert dismissals.all_dismissals(db_session) == {
        ("subscriptions", "EXAMPLE STREAM"): 1399,
        ("price_rise", "EXAMPLE STREAM"): 2400,
    }


def test_delete_removes_only_the_named_dismissal_and_a_missing_one_is_fine(
    db_session: Session,
) -> None:
    dismissals.upsert(db_session, "subscriptions", "EXAMPLE STREAM", 1399)
    dismissals.upsert(db_session, "price_rise", "EXAMPLE STREAM", 2400)
    dismissals.delete_one(db_session, "subscriptions", "EXAMPLE STREAM")
    dismissals.delete_one(db_session, "subscriptions", "EXAMPLE STREAM")
    db_session.commit()
    assert dismissals.all_dismissals(db_session) == {("price_rise", "EXAMPLE STREAM"): 2400}
