-- Add password-change timestamp used to revoke tokens issued before a password change.
-- Existing accounts and records are preserved; null means no password change has
-- occurred since this migration was applied.

ALTER TABLE users
    ADD COLUMN IF NOT EXISTS password_changed_at TIMESTAMPTZ;
