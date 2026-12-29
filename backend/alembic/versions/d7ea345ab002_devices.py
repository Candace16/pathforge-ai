"""Private browser pairing requests and independent device sessions."""
from alembic import op
revision = "d7ea345ab002"
down_revision = "b31c4047ed8e"

def upgrade():
    op.execute("""
    CREATE SCHEMA IF NOT EXISTS pathforge_private;
    REVOKE ALL ON SCHEMA pathforge_private FROM PUBLIC, anon, authenticated;
    CREATE TABLE pathforge_private.devices (
      digest text PRIMARY KEY,
      recipient text NOT NULL,
      code text,
      created_at timestamptz NOT NULL DEFAULT now(),
      expires_at timestamptz NOT NULL DEFAULT now() + interval '5 minutes',
      user_id uuid REFERENCES auth.users(id) ON DELETE CASCADE,
      approved_at timestamptz,
      CHECK (code IS NOT NULL OR user_id IS NOT NULL)
    );
    ALTER TABLE pathforge_private.devices ENABLE ROW LEVEL SECURITY;
    REVOKE ALL ON pathforge_private.devices FROM PUBLIC, anon, authenticated;
    CREATE INDEX devices_expiry ON pathforge_private.devices(expires_at);
    CREATE INDEX devices_recipient ON pathforge_private.devices(recipient,created_at);
    """)

def downgrade():
    op.execute("DROP TABLE pathforge_private.devices")
