-- Run on a disposable PostgreSQL database as the migration administrator.
BEGIN;
CREATE ROLE helm_isolation_test NOLOGIN;
GRANT USAGE ON SCHEMA public TO helm_isolation_test;
GRANT SELECT, INSERT ON customers TO helm_isolation_test;
SET LOCAL ROLE helm_isolation_test;
DO $$
DECLARE
    first_id uuid := gen_random_uuid();
BEGIN
    IF NOT row_security_active('customers') THEN RAISE EXCEPTION 'RLS disabled'; END IF;
    PERFORM set_config('helm.tenant',first_id::text,true);
    INSERT INTO customers(workspace_id,id,merchant_ref) VALUES(first_id,gen_random_uuid(),'test');
    IF NOT EXISTS (SELECT FROM customers) THEN RAISE EXCEPTION 'own row invisible'; END IF;
    PERFORM set_config('helm.tenant',gen_random_uuid()::text,true);
    IF EXISTS (SELECT FROM customers) THEN RAISE EXCEPTION 'foreign read'; END IF;
    BEGIN
        INSERT INTO customers(workspace_id,id,merchant_ref) VALUES(first_id,gen_random_uuid(),'test2');
        RAISE EXCEPTION 'foreign write';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
END $$;
ROLLBACK;
