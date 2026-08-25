-- GOVFLOW_LOT: setup
BEGIN;
CREATE EXTENSION IF NOT EXISTS postgres_fdw;
DROP SERVER IF EXISTS govflow_sema_source CASCADE;
DROP SCHEMA IF EXISTS govflow_sema_source CASCADE;
DROP SCHEMA IF EXISTS govflow_migration CASCADE;

CREATE SERVER govflow_sema_source
FOREIGN DATA WRAPPER postgres_fdw
OPTIONS (host :'source_host', dbname :'source_database', port '5432');
CREATE USER MAPPING FOR redmine
SERVER govflow_sema_source
OPTIONS (user :'source_user', password :'source_password');
CREATE SCHEMA govflow_sema_source;
IMPORT FOREIGN SCHEMA public
FROM SERVER govflow_sema_source
INTO govflow_sema_source;

CREATE SCHEMA govflow_migration;
CREATE TABLE govflow_migration.audit (
  lot text NOT NULL,
  table_name text NOT NULL,
  source_rows bigint NOT NULL,
  target_before bigint NOT NULL,
  inserted_rows bigint NOT NULL,
  target_after bigint NOT NULL,
  checked_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (lot, table_name)
);

CREATE FUNCTION govflow_migration.import_tables(lot_name text, names text[])
RETURNS void
LANGUAGE plpgsql
AS $$
DECLARE
  table_item text;
  columns_sql text;
  source_count bigint;
  before_count bigint;
  inserted_count bigint;
  after_count bigint;
BEGIN
  FOREACH table_item IN ARRAY names LOOP
    SELECT string_agg(format('%I', target.column_name), ', ' ORDER BY target.ordinal_position)
    INTO columns_sql
    FROM information_schema.columns target
    WHERE target.table_schema = 'public'
      AND target.table_name = table_item
      AND EXISTS (
        SELECT 1
        FROM information_schema.columns source
        WHERE source.table_schema = 'govflow_sema_source'
          AND source.table_name = target.table_name
          AND source.column_name = target.column_name
      );

    IF columns_sql IS NULL THEN
      RAISE EXCEPTION 'Tabela ou colunas ausentes: %', table_item;
    END IF;

    EXECUTE format('SELECT count(*) FROM govflow_sema_source.%I', table_item)
    INTO source_count;
    EXECUTE format('SELECT count(*) FROM public.%I', table_item)
    INTO before_count;
    EXECUTE format(
      'INSERT INTO public.%I (%s) SELECT %s FROM govflow_sema_source.%I',
      table_item,
      columns_sql,
      columns_sql,
      table_item
    );
    GET DIAGNOSTICS inserted_count = ROW_COUNT;
    EXECUTE format('SELECT count(*) FROM public.%I', table_item)
    INTO after_count;

    IF inserted_count <> source_count OR after_count <> before_count + source_count THEN
      RAISE EXCEPTION
        'Contagem divergente em %: source %, before %, inserted %, after %',
        table_item,
        source_count,
        before_count,
        inserted_count,
        after_count;
    END IF;

    INSERT INTO govflow_migration.audit(
      lot, table_name, source_rows, target_before, inserted_rows, target_after
    ) VALUES (
      lot_name, table_item, source_count, before_count, inserted_count, after_count
    );
  END LOOP;
END
$$;
COMMIT;

-- GOVFLOW_LOT: remap_rc1
BEGIN;
SET LOCAL session_replication_role = replica;

CREATE TABLE govflow_migration.map_users AS
SELECT id AS old_id,
       CASE
         WHEN type = 'AnonymousUser' THEN 2
         ELSE (SELECT max(id) + 1000 FROM govflow_sema_source.users) + id
       END::integer AS new_id,
       type
FROM public.users;
ALTER TABLE govflow_migration.map_users ADD PRIMARY KEY (old_id);

DO $$
DECLARE
  item record;
BEGIN
  FOR item IN
    SELECT table_name, column_name
    FROM information_schema.columns
    WHERE table_schema = 'public'
      AND table_name <> 'users'
      AND (
        column_name IN (
          'user_id', 'author_id', 'assigned_to_id', 'updated_by_id',
          'resource_owner_id', 'default_assigned_to_id', 'group_id'
        )
        OR column_name LIKE '%_user_id'
      )
  LOOP
    EXECUTE format(
      'UPDATE public.%I value SET %I = map.new_id '
      'FROM govflow_migration.map_users map WHERE value.%I = map.old_id',
      item.table_name,
      item.column_name,
      item.column_name
    );
  END LOOP;
END
$$;

UPDATE custom_values value
SET customized_id = map.new_id
FROM govflow_migration.map_users map
WHERE value.customized_type = 'User' AND value.customized_id = map.old_id;
UPDATE journals value
SET journalized_id = map.new_id
FROM govflow_migration.map_users map
WHERE value.journalized_type = 'User' AND value.journalized_id = map.old_id;
UPDATE attachments value
SET container_id = map.new_id
FROM govflow_migration.map_users map
WHERE value.container_type = 'User' AND value.container_id = map.old_id;
UPDATE watchers value
SET watchable_id = map.new_id
FROM govflow_migration.map_users map
WHERE value.watchable_type = 'User' AND value.watchable_id = map.old_id;

UPDATE custom_values value
SET value = map.new_id::text
FROM govflow_migration.map_users map
JOIN custom_fields field ON field.field_format = 'user'
WHERE value.custom_field_id = field.id AND value.value = map.old_id::text;
UPDATE journal_details value
SET old_value = map.new_id::text
FROM govflow_migration.map_users map
WHERE value.property = 'attr'
  AND value.prop_key IN ('assigned_to_id', 'author_id', 'user_id')
  AND value.old_value = map.old_id::text;
UPDATE journal_details value
SET value = map.new_id::text
FROM govflow_migration.map_users map
WHERE value.property = 'attr'
  AND value.prop_key IN ('assigned_to_id', 'author_id', 'user_id')
  AND value.value = map.old_id::text;
UPDATE public.users value SET id = map.new_id
FROM govflow_migration.map_users map
WHERE value.id = map.old_id AND map.type <> 'AnonymousUser';
DELETE FROM public.users WHERE type = 'AnonymousUser';

CREATE TABLE govflow_migration.map_projects AS
SELECT id AS old_id,
       ((SELECT max(id) FROM govflow_sema_source.projects) + 1000 + id)::integer AS new_id
FROM public.projects;
ALTER TABLE govflow_migration.map_projects ADD PRIMARY KEY (old_id);

DO $$
DECLARE
  item record;
BEGIN
  FOR item IN
    SELECT table_name, column_name
    FROM information_schema.columns
    WHERE table_schema = 'public'
      AND table_name <> 'projects'
      AND column_name = 'project_id'
  LOOP
    EXECUTE format(
      'UPDATE public.%I value SET project_id = map.new_id '
      'FROM govflow_migration.map_projects map WHERE value.project_id = map.old_id',
      item.table_name
    );
  END LOOP;
END
$$;
UPDATE projects value SET parent_id = map.new_id
FROM govflow_migration.map_projects map WHERE value.parent_id = map.old_id;
UPDATE custom_values value SET customized_id = map.new_id
FROM govflow_migration.map_projects map
WHERE value.customized_type = 'Project' AND value.customized_id = map.old_id;
UPDATE journals value SET journalized_id = map.new_id
FROM govflow_migration.map_projects map
WHERE value.journalized_type = 'Project' AND value.journalized_id = map.old_id;
UPDATE attachments value SET container_id = map.new_id
FROM govflow_migration.map_projects map
WHERE value.container_type = 'Project' AND value.container_id = map.old_id;
UPDATE watchers value SET watchable_id = map.new_id
FROM govflow_migration.map_projects map
WHERE value.watchable_type = 'Project' AND value.watchable_id = map.old_id;
UPDATE journal_details value SET old_value = map.new_id::text
FROM govflow_migration.map_projects map
WHERE value.property = 'attr' AND value.prop_key = 'project_id'
  AND value.old_value = map.old_id::text;
UPDATE journal_details value SET value = map.new_id::text
FROM govflow_migration.map_projects map
WHERE value.property = 'attr' AND value.prop_key = 'project_id'
  AND value.value = map.old_id::text;
UPDATE projects value SET id = map.new_id
FROM govflow_migration.map_projects map WHERE value.id = map.old_id;

CREATE TABLE govflow_migration.map_versions AS
SELECT id AS old_id,
       ((SELECT coalesce(max(id), 0) FROM govflow_sema_source.versions) + 1000 + id)::integer
         AS new_id
FROM public.versions;
ALTER TABLE govflow_migration.map_versions ADD PRIMARY KEY (old_id);
UPDATE issues value SET fixed_version_id = map.new_id
FROM govflow_migration.map_versions map WHERE value.fixed_version_id = map.old_id;
UPDATE projects value SET default_version_id = map.new_id
FROM govflow_migration.map_versions map WHERE value.default_version_id = map.old_id;
UPDATE journal_details value SET old_value = map.new_id::text
FROM govflow_migration.map_versions map
WHERE value.property = 'attr' AND value.prop_key = 'fixed_version_id'
  AND value.old_value = map.old_id::text;
UPDATE journal_details value SET value = map.new_id::text
FROM govflow_migration.map_versions map
WHERE value.property = 'attr' AND value.prop_key = 'fixed_version_id'
  AND value.value = map.old_id::text;
UPDATE versions value SET id = map.new_id
FROM govflow_migration.map_versions map WHERE value.id = map.old_id;

CREATE TABLE govflow_migration.map_issues AS
SELECT id AS old_id,
       ((SELECT max(id) FROM govflow_sema_source.issues) + 1000 + id)::integer AS new_id
FROM public.issues;
ALTER TABLE govflow_migration.map_issues ADD PRIMARY KEY (old_id);
UPDATE issues value SET parent_id = map.new_id
FROM govflow_migration.map_issues map WHERE value.parent_id = map.old_id;
UPDATE issue_relations value SET issue_from_id = map.new_id
FROM govflow_migration.map_issues map WHERE value.issue_from_id = map.old_id;
UPDATE issue_relations value SET issue_to_id = map.new_id
FROM govflow_migration.map_issues map WHERE value.issue_to_id = map.old_id;

DO $$
DECLARE
  item record;
BEGIN
  FOR item IN
    SELECT table_name
    FROM information_schema.columns
    WHERE table_schema = 'public'
      AND table_name <> 'issues'
      AND column_name = 'issue_id'
  LOOP
    EXECUTE format(
      'UPDATE public.%I value SET issue_id = map.new_id '
      'FROM govflow_migration.map_issues map WHERE value.issue_id = map.old_id',
      item.table_name
    );
  END LOOP;
END
$$;
UPDATE journals value SET journalized_id = map.new_id
FROM govflow_migration.map_issues map
WHERE value.journalized_type = 'Issue' AND value.journalized_id = map.old_id;
UPDATE custom_values value SET customized_id = map.new_id
FROM govflow_migration.map_issues map
WHERE value.customized_type = 'Issue' AND value.customized_id = map.old_id;
UPDATE attachments value SET container_id = map.new_id
FROM govflow_migration.map_issues map
WHERE value.container_type = 'Issue' AND value.container_id = map.old_id;
UPDATE watchers value SET watchable_id = map.new_id
FROM govflow_migration.map_issues map
WHERE value.watchable_type = 'Issue' AND value.watchable_id = map.old_id;
UPDATE reactions value SET reactable_id = map.new_id
FROM govflow_migration.map_issues map
WHERE value.reactable_type = 'Issue' AND value.reactable_id = map.old_id;
UPDATE journal_details value SET old_value = map.new_id::text
FROM govflow_migration.map_issues map
WHERE value.property = 'attr' AND value.prop_key = 'parent_id'
  AND value.old_value = map.old_id::text;
UPDATE journal_details value SET value = map.new_id::text
FROM govflow_migration.map_issues map
WHERE value.property = 'attr' AND value.prop_key = 'parent_id'
  AND value.value = map.old_id::text;
UPDATE issues value SET id = map.new_id
FROM govflow_migration.map_issues map WHERE value.id = map.old_id;

CREATE TABLE govflow_migration.map_journals AS
SELECT id AS old_id,
       ((SELECT max(id) FROM govflow_sema_source.journals) + 1000 + id)::integer AS new_id
FROM public.journals;
ALTER TABLE govflow_migration.map_journals ADD PRIMARY KEY (old_id);
UPDATE journal_details value SET journal_id = map.new_id
FROM govflow_migration.map_journals map WHERE value.journal_id = map.old_id;
UPDATE journals value SET id = map.new_id
FROM govflow_migration.map_journals map WHERE value.id = map.old_id;

CREATE TABLE govflow_migration.map_members AS
SELECT id AS old_id,
       ((SELECT max(id) FROM govflow_sema_source.members) + 1000 + id)::integer AS new_id
FROM public.members;
ALTER TABLE govflow_migration.map_members ADD PRIMARY KEY (old_id);
UPDATE member_roles value SET member_id = map.new_id
FROM govflow_migration.map_members map WHERE value.member_id = map.old_id;
UPDATE members value SET id = map.new_id
FROM govflow_migration.map_members map WHERE value.id = map.old_id;

CREATE TABLE govflow_migration.map_wikis AS
SELECT id AS old_id,
       ((SELECT coalesce(max(id), 0) FROM govflow_sema_source.wikis) + 1000 + id)::integer
         AS new_id
FROM public.wikis;
ALTER TABLE govflow_migration.map_wikis ADD PRIMARY KEY (old_id);
UPDATE wiki_pages value SET wiki_id = map.new_id
FROM govflow_migration.map_wikis map WHERE value.wiki_id = map.old_id;
UPDATE wikis value SET id = map.new_id
FROM govflow_migration.map_wikis map WHERE value.id = map.old_id;

DO $$
DECLARE
  table_item text;
  source_max bigint;
BEGIN
  FOREACH table_item IN ARRAY ARRAY[
    'custom_values', 'email_addresses', 'enabled_modules', 'journal_details',
    'member_roles', 'user_preferences', 'watchers'
  ] LOOP
    EXECUTE format('SELECT coalesce(max(id), 0) FROM govflow_sema_source.%I', table_item)
    INTO source_max;
    EXECUTE format(
      'UPDATE public.%I SET id = %s + 1000 + id',
      table_item,
      source_max
    );
  END LOOP;
END
$$;

SET LOCAL session_replication_role = origin;
COMMIT;

-- GOVFLOW_LOT: catalogs
BEGIN;
SET LOCAL session_replication_role = replica;
SELECT govflow_migration.import_tables(
  'catalogs',
  ARRAY[
    'auth_sources', 'issue_statuses', 'trackers', 'roles', 'enumerations',
    'custom_fields', 'custom_field_enumerations', 'custom_fields_projects',
    'custom_fields_roles', 'custom_fields_trackers', 'roles_managed_roles',
    'workflows'
  ]
);
SET LOCAL session_replication_role = origin;
COMMIT;

-- GOVFLOW_LOT: identities
BEGIN;
SET LOCAL session_replication_role = replica;
SELECT govflow_migration.import_tables(
  'identities',
  ARRAY['users', 'email_addresses', 'user_preferences', 'groups_users']
);
SET LOCAL session_replication_role = origin;
COMMIT;

-- GOVFLOW_LOT: projects
BEGIN;
SET LOCAL session_replication_role = replica;
SELECT govflow_migration.import_tables(
  'projects',
  ARRAY[
    'projects', 'enabled_modules', 'projects_trackers', 'members', 'member_roles'
  ]
);
SET LOCAL session_replication_role = origin;
COMMIT;

-- GOVFLOW_LOT: project_content
BEGIN;
SET LOCAL session_replication_role = replica;
SELECT govflow_migration.import_tables(
  'project_content',
  ARRAY[
    'versions', 'issue_categories', 'documents', 'wikis', 'wiki_pages',
    'wiki_contents', 'wiki_content_versions', 'wiki_redirects', 'news', 'boards',
    'messages', 'repositories'
  ]
);
SET LOCAL session_replication_role = origin;
COMMIT;

-- GOVFLOW_LOT: issues
BEGIN;
SET LOCAL session_replication_role = replica;
SELECT govflow_migration.import_tables(
  'issues', ARRAY['issues', 'custom_values', 'attachments']
);
SET LOCAL session_replication_role = origin;
COMMIT;

-- GOVFLOW_LOT: history
BEGIN;
SET LOCAL session_replication_role = replica;
SELECT govflow_migration.import_tables(
  'history', ARRAY['journals', 'journal_details']
);
SET LOCAL session_replication_role = origin;
COMMIT;

-- GOVFLOW_LOT: ancillary
BEGIN;
SET LOCAL session_replication_role = replica;
SELECT govflow_migration.import_tables(
  'ancillary',
  ARRAY[
    'issue_relations', 'watchers', 'time_entries', 'comments', 'changesets',
    'changes', 'changesets_issues', 'changeset_parents', 'imports', 'import_items'
  ]
);
SET LOCAL session_replication_role = origin;
COMMIT;

-- GOVFLOW_LOT: validate
BEGIN;
DO $$
DECLARE
  item record;
BEGIN
  FOR item IN
    SELECT table_name,
           pg_get_serial_sequence(format('public.%I', table_name), 'id') AS sequence_name
    FROM information_schema.columns
    WHERE table_schema = 'public' AND column_name = 'id'
  LOOP
    IF item.sequence_name IS NOT NULL THEN
      EXECUTE format(
        'SELECT setval(%L, COALESCE((SELECT max(id) FROM public.%I), 1), true)',
        item.sequence_name,
        item.table_name
      );
    END IF;
  END LOOP;
END
$$;

DO $$
DECLARE
  orphan_count bigint;
BEGIN
  SELECT count(*) INTO orphan_count
  FROM issues issue LEFT JOIN projects project ON project.id = issue.project_id
  WHERE project.id IS NULL;
  IF orphan_count <> 0 THEN RAISE EXCEPTION 'issues sem projeto: %', orphan_count; END IF;

  SELECT count(*) INTO orphan_count
  FROM issues issue LEFT JOIN issue_statuses status ON status.id = issue.status_id
  WHERE status.id IS NULL;
  IF orphan_count <> 0 THEN RAISE EXCEPTION 'issues sem status: %', orphan_count; END IF;

  SELECT count(*) INTO orphan_count
  FROM issues issue LEFT JOIN trackers tracker ON tracker.id = issue.tracker_id
  WHERE tracker.id IS NULL;
  IF orphan_count <> 0 THEN RAISE EXCEPTION 'issues sem tracker: %', orphan_count; END IF;

  SELECT count(*) INTO orphan_count
  FROM journals journal LEFT JOIN issues issue ON issue.id = journal.journalized_id
  WHERE journal.journalized_type = 'Issue' AND issue.id IS NULL;
  IF orphan_count <> 0 THEN RAISE EXCEPTION 'journals sem issue: %', orphan_count; END IF;

  SELECT count(*) INTO orphan_count
  FROM journal_details detail LEFT JOIN journals journal ON journal.id = detail.journal_id
  WHERE journal.id IS NULL;
  IF orphan_count <> 0 THEN RAISE EXCEPTION 'detalhes sem journal: %', orphan_count; END IF;
END
$$;

ANALYZE;
SELECT 'FINAL_PROJECTS=' || count(*) FROM projects;
SELECT 'FINAL_ISSUES=' || count(*) FROM issues;
SELECT 'FINAL_JOURNALS=' || count(*) FROM journals;
SELECT 'FINAL_ATTACHMENTS=' || count(*) FROM attachments;
SELECT 'FINAL_RELATIONS=' || count(*) FROM issue_relations;
SELECT 'FINAL_STATUSES=' || count(*) FROM issue_statuses;
SELECT 'FINAL_TRACKERS=' || count(*) FROM trackers;
SELECT 'FINAL_ROLES=' || count(*) FROM roles;
SELECT 'FINAL_CUSTOM_FIELDS=' || count(*) FROM custom_fields;
COMMIT;

-- GOVFLOW_LOT: cleanup
BEGIN;
DROP SCHEMA govflow_sema_source CASCADE;
DROP SERVER govflow_sema_source CASCADE;
DROP SCHEMA govflow_migration CASCADE;
DROP EXTENSION postgres_fdw;
COMMIT;
