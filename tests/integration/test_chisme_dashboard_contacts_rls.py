# ABOUTME: Pins what the dashboards' publishable (anon) key can do through the chisme_dashboard_contacts view.
# ABOUTME: Runs each statement as the anon role over the local stack's Postgres, the role PostgREST uses for that key.
from contextlib import contextmanager

import psycopg
import pytest

pytestmark = pytest.mark.integration

VIEW = "public.chisme_dashboard_contacts"


@contextmanager
def as_role(pg_conn, role):
    """Run statements as `role` inside a transaction that is always rolled back."""
    with pg_conn.transaction(force_rollback=True):
        pg_conn.execute(f"set local role {role}")
        yield pg_conn


def _visible_ids(pg_conn, role="anon"):
    with as_role(pg_conn, role) as conn:
        return {str(r[0]) for r in conn.execute(f"select id from {VIEW}").fetchall()}


def test_view_runs_with_caller_rights(pg_conn):
    row = pg_conn.execute(
        "select reloptions from pg_class where oid = %s::regclass", (VIEW,)
    ).fetchone()

    assert row is not None
    assert "security_invoker=true" in (row[0] or [])


@pytest.mark.parametrize("role", ["anon", "authenticated"])
def test_dashboard_roles_hold_only_select_on_the_view(pg_conn, role):
    privileges = ["SELECT", "INSERT", "UPDATE", "DELETE", "TRUNCATE", "REFERENCES", "TRIGGER"]
    held = {
        p for p in privileges
        if pg_conn.execute("select has_table_privilege(%s, %s, %s)", (role, VIEW, p)).fetchone()[0]
    }

    assert held == {"SELECT"}


def test_anon_sees_bot_created_contacts_in_every_dashboard_range(pg_conn, factories):
    # Chismebot never writes lifetime_value, so these mirror real Fridge, Stovetop and Oven rows.
    fridge = factories.chisme_contact("Dash Fridge Probe", hotlist_temperature=50)
    stovetop = factories.chisme_contact("Dash Stovetop Probe", hotlist_temperature=80)
    oven = factories.chisme_contact("Dash Oven Probe", hotlist_temperature=100)
    parked = factories.chisme_contact(
        "Dash Parked Probe", hotlist_temperature=-5, do_not_pursue=True
    )

    visible = _visible_ids(pg_conn)

    assert {fridge["id"], stovetop["id"], oven["id"], parked["id"]} <= visible


def test_anon_cannot_see_contacts_outside_the_hotlist_range(pg_conn, factories):
    hidden = factories.chisme_contact("Dash Out Of Range Probe", hotlist_temperature=150)
    unset = factories.chisme_contact("Dash No Temperature Probe", hotlist_temperature=None)

    visible = _visible_ids(pg_conn)

    assert hidden["id"] not in visible
    assert unset["id"] not in visible


def test_authenticated_sees_no_contacts(pg_conn, factories):
    factories.chisme_contact("Dash Authenticated Probe", hotlist_temperature=50)

    assert _visible_ids(pg_conn, "authenticated") == set()


def test_anon_can_return_a_parked_contact_to_the_fridge(pg_conn, factories):
    # customers.html returnCustomerToFridge: update by id and read the row back.
    parked = factories.chisme_contact(
        "Dash Return Probe", hotlist_temperature=-5, do_not_pursue=True
    )

    with as_role(pg_conn, "anon") as conn:
        rows = conn.execute(
            f"update {VIEW} set hotlist_temperature = 50, do_not_pursue = false "
            "where id = %s returning id, hotlist_temperature, do_not_pursue",
            (parked["id"],),
        ).fetchall()

    assert [(str(r[0]), r[1], r[2]) for r in rows] == [(parked["id"], 50, False)]


@pytest.mark.parametrize(
    "statement",
    [
        f"insert into {VIEW} (name) values ('Dash Injected Contact')",
        f"delete from {VIEW}",
        f"update {VIEW} set phone = '0000000000'",
    ],
    ids=["insert", "delete", "update-other-column"],
)
def test_anon_cannot_write_contacts_beyond_temperature_through_the_view(
    pg_conn, factories, statement
):
    factories.chisme_contact("Dash Write Probe", hotlist_temperature=50, phone="2105550150")

    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        with as_role(pg_conn, "anon") as conn:
            conn.execute(statement)
