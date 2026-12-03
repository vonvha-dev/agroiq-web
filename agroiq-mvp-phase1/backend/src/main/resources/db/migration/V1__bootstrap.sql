CREATE TABLE app_metadata (
    key VARCHAR(80) PRIMARY KEY,
    value VARCHAR(200) NOT NULL
);
INSERT INTO app_metadata (key, value) VALUES ('schema_version', '1');
