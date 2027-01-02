ALTER TABLE assurance.blockchain_identities
ADD COLUMN certificate_sha256 CHAR(64)
CHECK (certificate_sha256 ~ '^[0-9a-f]{64}$');
