\set ON_ERROR_STOP on

SELECT 'CREATE ROLE carbon_app LOGIN'
WHERE NOT EXISTS (
    SELECT 1 FROM pg_roles
    WHERE rolname = 'carbon_app'
)
\gexec

ALTER ROLE carbon_app WITH
    LOGIN
    NOSUPERUSER
    NOCREATEDB
    NOCREATEROLE
    NOREPLICATION
    NOBYPASSRLS
    PASSWORD :'app_password';

REVOKE ALL ON DATABASE carbon_assurance FROM PUBLIC;

GRANT CONNECT ON DATABASE carbon_assurance
TO carbon_app;

REVOKE CREATE ON SCHEMA public FROM PUBLIC;

CREATE SCHEMA IF NOT EXISTS assurance
AUTHORIZATION carbon;

REVOKE ALL ON SCHEMA assurance FROM PUBLIC;

GRANT USAGE ON SCHEMA assurance TO carbon_app;

ALTER ROLE carbon_app
IN DATABASE carbon_assurance
SET search_path TO assurance;
