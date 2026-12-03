-- Commercial records are additive: V1 and V2 remain unchanged.
CREATE TABLE destinations (
 id uuid PRIMARY KEY, company_id uuid NOT NULL REFERENCES companies(id),
 name text NOT NULL, price numeric(12,2) NOT NULL CHECK(price>=0), active boolean NOT NULL DEFAULT true,
 UNIQUE(company_id,name)
);
CREATE TABLE destination_rules (
 company_id uuid NOT NULL REFERENCES companies(id), category text NOT NULL CHECK(category IN ('dm','dp','pl','cp','ox')),
 destination_id uuid NOT NULL REFERENCES destinations(id), PRIMARY KEY(company_id,category)
);
CREATE TABLE valuations (
 batch_id text PRIMARY KEY REFERENCES batches(id), mode text NOT NULL CHECK(mode IN ('REAL','ESTIMATED')),
 sample_count integer NOT NULL CHECK(sample_count>=0), total_kg numeric(14,3) NOT NULL CHECK(total_kg>=0),
 gross numeric(20,2) NOT NULL CHECK(gross>=0), created_by uuid NOT NULL REFERENCES app_users(id),
 updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE valuation_lines (
 id uuid PRIMARY KEY, batch_id text NOT NULL REFERENCES valuations(batch_id), destination_id uuid NOT NULL REFERENCES destinations(id),
 destination_name text NOT NULL, kg numeric(14,3) NOT NULL CHECK(kg>0), price numeric(12,2) NOT NULL CHECK(price>=0),
 value numeric(20,2) NOT NULL CHECK(value>=0), UNIQUE(batch_id,destination_id)
);
CREATE TABLE listings (
 id uuid PRIMARY KEY, line_id uuid NOT NULL UNIQUE REFERENCES valuation_lines(id), batch_id text NOT NULL REFERENCES batches(id),
 company_id uuid NOT NULL REFERENCES companies(id), destination_name text NOT NULL,
 kg numeric(14,3) NOT NULL CHECK(kg>0), price numeric(12,2) NOT NULL CHECK(price>0),
 pickup_date date NOT NULL, notes text NOT NULL DEFAULT '', created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE purchase_orders (
 id uuid PRIMARY KEY, listing_id uuid NOT NULL REFERENCES listings(id), buyer_company_id uuid NOT NULL REFERENCES companies(id),
 created_by uuid NOT NULL REFERENCES app_users(id), kg numeric(14,3) NOT NULL CHECK(kg>0),
 price numeric(12,2) NOT NULL CHECK(price>0), gross numeric(20,2) NOT NULL, commission numeric(20,2) NOT NULL,
 status text NOT NULL CHECK(status IN ('PENDING','ACCEPTED','REJECTED','CANCELLED','COMPLETED')),
 created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX listings_company_idx ON listings(company_id);
CREATE INDEX orders_listing_idx ON purchase_orders(listing_id);
CREATE INDEX orders_buyer_idx ON purchase_orders(buyer_company_id);
UPDATE app_metadata SET value='3' WHERE key='schema_version';
