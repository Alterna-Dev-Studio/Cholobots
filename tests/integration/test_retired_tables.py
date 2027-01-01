# ABOUTME: Exercises the retired-table migration against real local PostgreSQL.
# ABOUTME: Verifies atomic retirement, idempotence, and preservation on failures.

import re
from pathlib import Path

import psycopg
import pytest

pytestmark = pytest.mark.integration
ROOT = Path(__file__).resolve().parents[2]
BASELINE = (ROOT / 'supabase/migrations/20261109194905_remote_baseline.sql').read_text()
MIGRATION = next((ROOT / 'supabase/migrations').glob('*_reconcile_retired_tables.sql')).read_text()
TARGETS = {
    'chisme_load_events', 'cholo_build_steps', 'cholo_build_templates',
    'cholo_job_builds', 'cholo_job_equipment', 'cholo_job_observations',
    'cholo_job_steps', 'crudobot_jobs', 'guard_job_items',
    'guard_job_transactions', 'metiche_goals', 'metiche_weekly_plans',
}


def tables(conn):
    return dict(conn.execute("""
        SELECT c.relname, c.oid FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p')
    """).fetchall())


def restore(conn, omitted=frozenset()):
    """Use the real historical table definitions and constraints, in their original order."""
    statements = BASELINE.split(';')
    for kind in ('CREATE TABLE', 'PRIMARY KEY', 'FOREIGN KEY'):
        for statement in statements:
            match = re.search(r'(?:CREATE TABLE IF NOT EXISTS|ALTER TABLE ONLY) "public"\."([^"]+)"', statement)
            if not match or match.group(1) not in TARGETS - omitted or kind not in statement:
                continue
            if kind == 'FOREIGN KEY':
                target = re.search(r'REFERENCES "public"\."([^"]+)"', statement)
                assert target and target.group(1) in TARGETS - omitted
            conn.execute(statement)


def view_exists(conn):
    return conn.execute("SELECT to_regclass('public.chisme_dashboard_contacts') IS NOT NULL").fetchone()[0]


def assert_retired(conn, before):
    assert tables(conn) == {name: oid for name, oid in before.items() if name not in TARGETS}
    assert view_exists(conn)


def test_empty_tables_and_internal_foreign_keys_retire_together(pg_conn):
    with pg_conn.transaction(force_rollback=True):
        restore(pg_conn)
        before = tables(pg_conn)
        assert TARGETS <= before.keys()
        count = pg_conn.execute("""
            SELECT count(*) FROM pg_constraint WHERE contype = 'f'
            AND conrelid IN (SELECT oid FROM pg_class WHERE relnamespace = 'public'::regnamespace AND relname = ANY(%s))
        """, (list(TARGETS),)).fetchone()[0]
        assert count == 7
        pg_conn.execute(MIGRATION)
        assert_retired(pg_conn, before)


def test_all_absent_is_idempotent(pg_conn):
    with pg_conn.transaction(force_rollback=True):
        before = tables(pg_conn)
        assert not TARGETS & before.keys()
        pg_conn.execute(MIGRATION)
        assert tables(pg_conn) == before
        assert view_exists(pg_conn)


def test_subset_already_absent(pg_conn):
    with pg_conn.transaction(force_rollback=True):
        restore(pg_conn, {'guard_job_items', 'chisme_load_events'})
        before = tables(pg_conn)
        assert TARGETS & before.keys() == TARGETS - {'guard_job_items', 'chisme_load_events'}
        pg_conn.execute(MIGRATION)
        assert_retired(pg_conn, before)


def test_row_aborts_and_preserves_all_tables(pg_conn):
    with pg_conn.transaction(force_rollback=True):
        restore(pg_conn)
        pg_conn.execute("INSERT INTO public.metiche_weekly_plans (user_id, channel_id, week_of) VALUES ('fictional-user', 'fictional-channel', '2026-12-28')")
        before = tables(pg_conn)
        with pytest.raises(psycopg.errors.RaiseException, match='metiche_weekly_plans'):
            with pg_conn.transaction():
                pg_conn.execute(MIGRATION)
        assert tables(pg_conn) == before
        row = pg_conn.execute('SELECT user_id, channel_id, week_of FROM public.metiche_weekly_plans').fetchone()
        assert row[:2] == ('fictional-user', 'fictional-channel')
        assert str(row[2]) == '2026-12-28'
        assert view_exists(pg_conn)


def test_external_view_aborts_and_survives(pg_conn):
    with pg_conn.transaction(force_rollback=True):
        restore(pg_conn)
        pg_conn.execute('CREATE VIEW public.retirement_test_dependency AS SELECT id FROM public.metiche_weekly_plans')
        before = tables(pg_conn)
        with pytest.raises(psycopg.errors.DependentObjectsStillExist) as error:
            with pg_conn.transaction():
                pg_conn.execute(MIGRATION)
        assert error.value.sqlstate == '2BP01'
        assert tables(pg_conn) == before
        assert pg_conn.execute('SELECT count(*) FROM public.retirement_test_dependency').fetchone()[0] == 0
        assert view_exists(pg_conn)
