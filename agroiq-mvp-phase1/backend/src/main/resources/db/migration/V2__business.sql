CREATE TABLE companies (
 id uuid PRIMARY KEY, name text NOT NULL, normalized_name text NOT NULL,
 kind text NOT NULL CHECK(kind IN ('PACKING','BUYER')), UNIQUE(kind, normalized_name)
);
CREATE TABLE app_users (
 id uuid PRIMARY KEY, email text UNIQUE NOT NULL, full_name text NOT NULL, password_hash text NOT NULL,
 role text NOT NULL CHECK(role IN ('ADMIN','SUPERVISOR','OPERARIO','COMPRADOR')),
 status text NOT NULL CHECK(status IN ('PENDING','APPROVED','REJECTED')),
 requested_company text, company_id uuid REFERENCES companies(id), created_at timestamptz NOT NULL DEFAULT now(),
 CHECK(role = 'ADMIN' OR status <> 'APPROVED' OR company_id IS NOT NULL)
);
CREATE TABLE auth_tokens (
 token_hash text PRIMARY KEY, user_id uuid NOT NULL REFERENCES app_users(id) ON DELETE CASCADE,
 expires_at timestamptz NOT NULL
);
CREATE TABLE batches (
 id text PRIMARY KEY, company_id uuid NOT NULL REFERENCES companies(id),
 reception_date date NOT NULL, weight_kg numeric(14,3) NOT NULL CHECK(weight_kg > 0),
 origin text NOT NULL, notes text NOT NULL DEFAULT '', created_by uuid NOT NULL REFERENCES app_users(id),
 created_at timestamptz NOT NULL DEFAULT now()
);
CREATE SEQUENCE batch_code_seq;
CREATE TABLE inspections (
 id uuid PRIMARY KEY, batch_id text NOT NULL REFERENCES batches(id), image_bytes bytea NOT NULL,
 mime text NOT NULL, filename text NOT NULL, sha256 text NOT NULL, prediction text NOT NULL,
 final_category text CHECK(final_category IN ('dm','dp','pl','cp','ox')),
 review_note text, reviewed_by uuid REFERENCES app_users(id), reviewed_at timestamptz,
 created_by uuid NOT NULL REFERENCES app_users(id), created_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(batch_id,sha256)
);
CREATE TABLE batch_events (
 id bigserial PRIMARY KEY, batch_id text NOT NULL REFERENCES batches(id), actor_id uuid NOT NULL REFERENCES app_users(id),
 kind text NOT NULL, detail text NOT NULL, created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX batches_company_idx ON batches(company_id);
CREATE INDEX inspections_batch_idx ON inspections(batch_id);
UPDATE app_metadata SET value='2' WHERE key='schema_version';
