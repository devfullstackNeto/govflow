BEGIN;
SET LOCAL session_replication_role = replica;

-- O clone e descartavel. Toda transformacao abaixo prepara apenas a convergencia,
-- mantendo o checkpoint PostgreSQL original sem alteracoes.

CREATE TEMP TABLE map_status (old_id integer PRIMARY KEY, new_id integer NOT NULL);
INSERT INTO map_status SELECT id, 10000 + id FROM issue_statuses;

UPDATE issues value
SET status_id = map.new_id
FROM map_status map
WHERE value.status_id = map.old_id;

UPDATE workflows value
SET old_status_id = map.new_id
FROM map_status map
WHERE value.old_status_id = map.old_id;

UPDATE workflows value
SET new_status_id = map.new_id
FROM map_status map
WHERE value.new_status_id = map.old_id;

UPDATE journal_details value
SET old_value = map.new_id::text
FROM map_status map
WHERE value.property = 'attr'
  AND value.prop_key = 'status_id'
  AND value.old_value = map.old_id::text;

UPDATE journal_details value
SET value = map.new_id::text
FROM map_status map
WHERE value.property = 'attr'
  AND value.prop_key = 'status_id'
  AND value.value = map.old_id::text;

UPDATE issue_statuses value
SET id = map.new_id,
    name = CASE
      WHEN lower(trim(value.name)) IN (
        'backlog',
        'em análise',
        'em desenvolvimento',
        'em execução',
        'em homologação'
      ) THEN left(value.name, 21) || ' [LEGADO]'
      ELSE value.name
    END
FROM map_status map
WHERE value.id = map.old_id;

CREATE TEMP TABLE map_tracker (old_id integer PRIMARY KEY, new_id integer NOT NULL);
INSERT INTO map_tracker SELECT id, 10000 + id FROM trackers;

UPDATE issues value SET tracker_id = map.new_id FROM map_tracker map
WHERE value.tracker_id = map.old_id;
UPDATE workflows value SET tracker_id = map.new_id FROM map_tracker map
WHERE value.tracker_id = map.old_id;
UPDATE projects_trackers value SET tracker_id = map.new_id FROM map_tracker map
WHERE value.tracker_id = map.old_id;
UPDATE custom_fields_trackers value SET tracker_id = map.new_id FROM map_tracker map
WHERE value.tracker_id = map.old_id;
UPDATE journal_details value SET old_value = map.new_id::text FROM map_tracker map
WHERE value.property = 'attr' AND value.prop_key = 'tracker_id'
  AND value.old_value = map.old_id::text;
UPDATE journal_details value SET value = map.new_id::text FROM map_tracker map
WHERE value.property = 'attr' AND value.prop_key = 'tracker_id'
  AND value.value = map.old_id::text;
UPDATE trackers value SET id = map.new_id FROM map_tracker map
WHERE value.id = map.old_id;

CREATE TEMP TABLE map_role (old_id integer PRIMARY KEY, new_id integer NOT NULL);
INSERT INTO map_role
SELECT id, 10000 + id FROM roles WHERE id NOT IN (1, 2);

UPDATE member_roles value SET role_id = map.new_id FROM map_role map
WHERE value.role_id = map.old_id;
UPDATE workflows value SET role_id = map.new_id FROM map_role map
WHERE value.role_id = map.old_id;
UPDATE custom_fields_roles value SET role_id = map.new_id FROM map_role map
WHERE value.role_id = map.old_id;
UPDATE queries_roles value SET role_id = map.new_id FROM map_role map
WHERE value.role_id = map.old_id;
UPDATE roles_managed_roles value SET role_id = map.new_id FROM map_role map
WHERE value.role_id = map.old_id;
UPDATE roles_managed_roles value SET managed_role_id = map.new_id FROM map_role map
WHERE value.managed_role_id = map.old_id;
UPDATE roles value SET id = map.new_id FROM map_role map
WHERE value.id = map.old_id;
DELETE FROM roles WHERE id IN (1, 2);

-- Quarentena obrigatoria: nem o campo, nem valores, nem historico/permissoes.
DELETE FROM custom_values WHERE custom_field_id = 49;
DELETE FROM journal_details WHERE property = 'cf' AND prop_key = '49';
DELETE FROM custom_fields_projects WHERE custom_field_id = 49;
DELETE FROM custom_fields_roles WHERE custom_field_id = 49;
DELETE FROM custom_fields_trackers WHERE custom_field_id = 49;
DELETE FROM custom_field_enumerations WHERE custom_field_id = 49;
DELETE FROM workflows WHERE field_name = 'cf_49';
DELETE FROM custom_fields WHERE id = 49;

CREATE TEMP TABLE map_custom_field (
  old_id integer PRIMARY KEY,
  new_id integer NOT NULL
);
INSERT INTO map_custom_field SELECT id, 10000 + id FROM custom_fields;

UPDATE custom_values value SET custom_field_id = map.new_id
FROM map_custom_field map WHERE value.custom_field_id = map.old_id;
UPDATE custom_fields_projects value SET custom_field_id = map.new_id
FROM map_custom_field map WHERE value.custom_field_id = map.old_id;
UPDATE custom_fields_roles value SET custom_field_id = map.new_id
FROM map_custom_field map WHERE value.custom_field_id = map.old_id;
UPDATE custom_fields_trackers value SET custom_field_id = map.new_id
FROM map_custom_field map WHERE value.custom_field_id = map.old_id;
UPDATE custom_field_enumerations value SET custom_field_id = map.new_id
FROM map_custom_field map WHERE value.custom_field_id = map.old_id;
UPDATE journal_details value SET prop_key = map.new_id::text
FROM map_custom_field map
WHERE value.property = 'cf' AND value.prop_key = map.old_id::text;
UPDATE workflows value SET field_name = 'cf_' || map.new_id::text
FROM map_custom_field map
WHERE value.field_name = 'cf_' || map.old_id::text;
UPDATE custom_fields value
SET id = map.new_id,
    name = CASE
      WHEN lower(trim(value.name)) IN ('contrato', 'ordem de serviço', 'solicitante')
      THEN left(value.name, 21) || ' [LEGADO]'
      ELSE value.name
    END
FROM map_custom_field map
WHERE value.id = map.old_id;

CREATE TEMP TABLE map_enumeration (
  old_id integer PRIMARY KEY,
  new_id integer NOT NULL
);
INSERT INTO map_enumeration
SELECT id,
       CASE
         WHEN type = 'IssuePriority' AND lower(trim(name)) = 'baixa' THEN 1
         WHEN type = 'IssuePriority' AND lower(trim(name)) = 'alta' THEN 3
         ELSE 10000 + id
       END
FROM enumerations;

UPDATE issues value SET priority_id = map.new_id FROM map_enumeration map
WHERE value.priority_id = map.old_id;
UPDATE time_entries value SET activity_id = map.new_id FROM map_enumeration map
WHERE value.activity_id = map.old_id;
UPDATE documents value SET category_id = map.new_id FROM map_enumeration map
WHERE value.category_id = map.old_id;
UPDATE roles value SET default_time_entry_activity_id = map.new_id
FROM map_enumeration map WHERE value.default_time_entry_activity_id = map.old_id;
UPDATE enumerations value SET parent_id = map.new_id FROM map_enumeration map
WHERE value.parent_id = map.old_id;
UPDATE journal_details value SET old_value = map.new_id::text
FROM map_enumeration map
WHERE value.property = 'attr'
  AND value.prop_key IN ('priority_id', 'activity_id')
  AND value.old_value = map.old_id::text;
UPDATE journal_details value SET value = map.new_id::text
FROM map_enumeration map
WHERE value.property = 'attr'
  AND value.prop_key IN ('priority_id', 'activity_id')
  AND value.value = map.old_id::text;
UPDATE enumerations value SET id = map.new_id FROM map_enumeration map
WHERE value.id = map.old_id AND map.new_id <> map.old_id;
DELETE FROM enumerations source
USING map_enumeration map
WHERE source.id = map.new_id
  AND map.old_id IN (1, 3)
  AND map.new_id = map.old_id;

CREATE TEMP TABLE map_auth_source (
  old_id integer PRIMARY KEY,
  new_id integer NOT NULL
);
INSERT INTO map_auth_source SELECT id, 10000 + id FROM auth_sources;
UPDATE users value SET auth_source_id = map.new_id FROM map_auth_source map
WHERE value.auth_source_id = map.old_id;
UPDATE auth_sources value
SET id = map.new_id,
    account = '',
    account_password = ''
FROM map_auth_source map
WHERE value.id = map.old_id;

-- IDs de workflow nao possuem valor historico externo; uma faixa calculada
-- acima do maior ID real evita colisao mesmo quando a origem possui lacunas.
CREATE TEMP TABLE map_workflow (old_id integer PRIMARY KEY, new_id integer NOT NULL);
INSERT INTO map_workflow
SELECT id, (SELECT max(id) + 1000 FROM workflows) + id FROM workflows;
UPDATE workflows value SET id = map.new_id
FROM map_workflow map WHERE value.id = map.old_id;

-- Tokens e credenciais operacionais da origem nunca atravessam a consolidacao.
TRUNCATE TABLE tokens;
UPDATE repositories
SET login = '',
    password = '',
    extra_info = NULL,
    url = regexp_replace(
      url,
      '^([a-zA-Z][a-zA-Z0-9+.-]*://)[^/@]+@',
      E'\\1'
    ),
    root_url = regexp_replace(
      root_url,
      '^([a-zA-Z][a-zA-Z0-9+.-]*://)[^/@]+@',
      E'\\1'
    );

-- Filtros salvos possuem IDs serializados do catalogo antigo. Ate existir um
-- conversor semantico comprovado, e mais seguro nao importar filtros incorretos.
TRUNCATE TABLE queries_roles;
TRUNCATE TABLE queries;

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
        'SELECT setval(%L, COALESCE((SELECT max(id) FROM %I), 1), true)',
        item.sequence_name,
        item.table_name
      );
    END IF;
  END LOOP;
END
$$;

SET LOCAL session_replication_role = origin;
COMMIT;
