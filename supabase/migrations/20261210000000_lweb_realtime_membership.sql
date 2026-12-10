-- L-Web Supabase Realtime membership and private Broadcast authorization.
-- Enrollment remains closed. No membership rows are created by this migration.
-- Apply only after reviewing the existing lweb schema baseline.

CREATE TABLE IF NOT EXISTS lweb.channel_members (
  membership_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  auth_user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  node_id BIGINT NOT NULL REFERENCES lweb.machines(node_id) ON DELETE CASCADE,
  topic TEXT NOT NULL CHECK (topic ~ '^lweb:mesh:[A-Za-z0-9_-]{1,64}$'),
  active BOOLEAN NOT NULL DEFAULT TRUE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (auth_user_id, node_id, topic)
);

ALTER TABLE lweb.channel_members ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON lweb.channel_members FROM PUBLIC, anon, authenticated, service_role;
GRANT USAGE ON SCHEMA lweb TO authenticated;
GRANT SELECT ON lweb.channel_members TO authenticated;

DROP POLICY IF EXISTS lweb_channel_members_read_own ON lweb.channel_members;
CREATE POLICY lweb_channel_members_read_own
  ON lweb.channel_members
  FOR SELECT TO authenticated
  USING (auth_user_id = (SELECT auth.uid()) AND active = TRUE);

-- Realtime evaluates these policies when a client joins a private channel.
-- Membership is explicit and operator-provisioned; this migration creates no members.
DROP POLICY IF EXISTS lweb_members_receive_frames ON realtime.messages;
CREATE POLICY lweb_members_receive_frames
  ON realtime.messages
  FOR SELECT TO authenticated
  USING (
    extension = 'broadcast'
    AND EXISTS (
      SELECT 1
      FROM lweb.channel_members AS cm
      WHERE cm.auth_user_id = (SELECT auth.uid())
        AND cm.topic = (SELECT realtime.topic())
        AND cm.active = TRUE
    )
  );

DROP POLICY IF EXISTS lweb_members_send_frames ON realtime.messages;
CREATE POLICY lweb_members_send_frames
  ON realtime.messages
  FOR INSERT TO authenticated
  WITH CHECK (
    extension = 'broadcast'
    AND EXISTS (
      SELECT 1
      FROM lweb.channel_members AS cm
      WHERE cm.auth_user_id = (SELECT auth.uid())
        AND cm.topic = (SELECT realtime.topic())
        AND cm.active = TRUE
    )
  );

-- IMPORTANT: Supabase Dashboard > Realtime Settings must also have
-- "Allow public access" disabled. RLS policies alone do not disable public topics.
