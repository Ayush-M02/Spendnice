-- Runs once, as the superuser, when the local or test database is first created.
-- Passwords here are for local use only. Managed environments create these roles themselves.

-- Owns the schema. Used by Alembic and nothing else.
CREATE ROLE spendnice_owner LOGIN PASSWORD 'spendnice';
-- Used by the API and worker. Can read and write rows but not change the schema.
CREATE ROLE spendnice_app LOGIN PASSWORD 'spendnice';

ALTER DATABASE spendnice OWNER TO spendnice_owner;
ALTER SCHEMA public OWNER TO spendnice_owner;
REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO spendnice_app;

ALTER DEFAULT PRIVILEGES FOR ROLE spendnice_owner IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO spendnice_app;
ALTER DEFAULT PRIVILEGES FOR ROLE spendnice_owner IN SCHEMA public
    GRANT USAGE, SELECT ON SEQUENCES TO spendnice_app;
