BEGIN;

CREATE EXTENSION IF NOT EXISTS postgres_fdw;
DROP SERVER IF EXISTS govflow_sema_plan CASCADE;
DROP SCHEMA IF EXISTS govflow_sema_plan CASCADE;

CREATE SERVER govflow_sema_plan
FOREIGN DATA WRAPPER postgres_fdw
OPTIONS (host :'source_host', dbname :'source_database', port '5432');

CREATE USER MAPPING FOR redmine
SERVER govflow_sema_plan
OPTIONS (user :'source_user', password :'source_password');

CREATE SCHEMA govflow_sema_plan;
IMPORT FOREIGN SCHEMA public
FROM SERVER govflow_sema_plan
INTO govflow_sema_plan;

SELECT 'TARGET_PROJECTS=' || count(*) FROM public.projects;
SELECT 'TARGET_ISSUES=' || count(*) FROM public.issues;
SELECT 'TARGET_JOURNALS=' || count(*) FROM public.journals;
SELECT 'SOURCE_PROJECTS=' || count(*) FROM govflow_sema_plan.projects;
SELECT 'SOURCE_ISSUES=' || count(*) FROM govflow_sema_plan.issues;
SELECT 'SOURCE_JOURNALS=' || count(*) FROM govflow_sema_plan.journals;
SELECT 'SOURCE_ATTACHMENTS=' || count(*) FROM govflow_sema_plan.attachments;
SELECT 'SOURCE_RELATIONS=' || count(*) FROM govflow_sema_plan.issue_relations;
SELECT 'SOURCE_CUSTOM_VALUES=' || count(*) FROM govflow_sema_plan.custom_values;
SELECT 'SOURCE_SECRET_VALUES=' || count(*)
FROM govflow_sema_plan.custom_values
WHERE custom_field_id = 49;

SELECT 'MISSING_TARGET_COLUMNS=' || count(*)
FROM information_schema.columns source_column
WHERE source_column.table_schema = 'govflow_sema_plan'
  AND NOT EXISTS (
    SELECT 1
    FROM information_schema.columns target_column
    WHERE target_column.table_schema = 'public'
      AND target_column.table_name = source_column.table_name
      AND target_column.column_name = source_column.column_name
  );

SELECT 'PROJECT_IDENTIFIER_COLLISIONS=' || count(*)
FROM public.projects target
JOIN govflow_sema_plan.projects source
  ON lower(target.identifier) = lower(source.identifier);

SELECT 'REAL_LOGIN_COLLISIONS=' || count(*)
FROM public.users target
JOIN govflow_sema_plan.users source
  ON lower(target.login) = lower(source.login)
WHERE target.type = 'User'
  AND source.type = 'User'
  AND coalesce(target.login, '') <> ''
  AND coalesce(source.login, '') <> '';

SELECT 'EMAIL_COLLISIONS=' || count(*)
FROM public.email_addresses target
JOIN govflow_sema_plan.email_addresses source
  ON lower(target.address) = lower(source.address);

SELECT 'ISSUE_ID_COLLISIONS=' || count(*)
FROM public.issues target
JOIN govflow_sema_plan.issues source USING (id);

SELECT 'PROJECT_ID_COLLISIONS=' || count(*)
FROM public.projects target
JOIN govflow_sema_plan.projects source USING (id);

SELECT 'TARGET_CORE_MIGRATIONS=' || count(*)
FROM public.schema_migrations
WHERE version IN (SELECT version FROM govflow_sema_plan.schema_migrations);

SELECT 'SOURCE_MIGRATIONS=' || count(*)
FROM govflow_sema_plan.schema_migrations;

ROLLBACK;
