// JWT-protected, stateless control-plane capability endpoint.
// It deliberately does not create invitations, enroll nodes, or expose database credentials.
const corsHeaders = {
  "Access-Control-Allow-Headers": "authorization, apikey, content-type",
  "Access-Control-Allow-Methods": "GET, OPTIONS",
};

Deno.serve((req: Request) => {
  if (req.method === "OPTIONS") {
    return new Response("ok", { headers: corsHeaders });
  }
  if (req.method !== "GET") {
    return Response.json({ error: "method_not_allowed" }, { status: 405, headers: corsHeaders });
  }

  // Supabase's Edge gateway verifies the caller JWT (verify_jwt=true).
  // Do not log or return the bearer token or user claims.
  const authorization = req.headers.get("authorization");
  if (!authorization?.startsWith("Bearer ")) {
    return Response.json({ error: "unauthorized" }, { status: 401, headers: corsHeaders });
  }

  return Response.json({
    service: "lweb-control",
    protocol: "lweb-supabase-realtime/0.1",
    status: "available",
    enrollment_enabled: false,
    public_channels_enabled: false,
    transport: "supabase-realtime-private-broadcast",
    frame_profile: "rp13e-x256-19-byte-experimental",
    guarantees: {
      relay_ack_is_not_peer_ack: true,
      receiver_must_verify_mac: true,
      receiver_must_check_replay: true,
      receiver_must_check_identity_and_revocation: true,
    },
  }, {
    headers: {
      ...corsHeaders,
      "Cache-Control": "no-store",
      "X-Content-Type-Options": "nosniff",
    },
  });
});
