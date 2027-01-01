-- Taiga #196: reconcile the 12 tables retired on 2026-12-24.
-- The reported retirement included a private export; independent verification is pending.
-- No production data belongs in this migration.
-- Fresh local databases have the empty tables from the historical baseline.
--
-- Fail closed if any remaining table contains data or has an external
-- dependency. The single DO statement makes all checks and drops atomic.
-- Apply through the normal migration workflow, not the hosted SQL editor.

DO $retire_tables$
DECLARE
    table_name text;
    qualified_name text;
    has_rows boolean;
    checked_tables text[] := ARRAY[]::text[];
BEGIN
    -- Fail rather than silently overlook rows hidden by an RLS policy.
    PERFORM set_config('row_security', 'off', true);

    FOREACH table_name IN ARRAY ARRAY[
        'chisme_load_events',
        'cholo_build_steps',
        'cholo_build_templates',
        'cholo_job_builds',
        'cholo_job_equipment',
        'cholo_job_observations',
        'cholo_job_steps',
        'crudobot_jobs',
        'guard_job_items',
        'guard_job_transactions',
        'metiche_goals',
        'metiche_weekly_plans'
    ]
    LOOP
        qualified_name := format('%I.%I', 'public', table_name);

        IF to_regclass(qualified_name) IS NULL THEN
            CONTINUE;
        END IF;

        -- Prevent a concurrent insert between the emptiness check and drop.
        EXECUTE format('LOCK TABLE %s IN ACCESS EXCLUSIVE MODE', qualified_name);
        EXECUTE format('SELECT EXISTS (SELECT 1 FROM %s)', qualified_name)
            INTO has_rows;

        IF has_rows THEN
            RAISE EXCEPTION 'Refusing retirement: % contains data', qualified_name
                USING HINT = 'Review and preserve the rows before retrying.';
        END IF;

        checked_tables := array_append(checked_tables, qualified_name);
    END LOOP;

    -- Drop only tables that were locked and verified empty, together so
    -- foreign keys between retired tables do not block the operation.
    -- RESTRICT protects any objects outside the retirement set.
    IF cardinality(checked_tables) > 0 THEN
        EXECUTE 'DROP TABLE ' || array_to_string(checked_tables, ', ') || ' RESTRICT';
    END IF;
END;
$retire_tables$;
