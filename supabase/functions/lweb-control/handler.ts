export function handleLwebControl(req: Request, allowedOrigins: string[] = []): Response {
  const origin = req.headers.get("origin");
  const cors: Record<string, string> = {};
  if (origin && allowedOrigins.includes(origin)) {
    cors["Access-Control-Allow-Origin"] = origin;
    cors["Vary"] = "Origin";
    cors["Access-Control-Allow-Headers"] = "authorization, apikey, content-type";
    cors["Access-Control-Allow-Methods"] = "GET, OPTIONS";
  }

  if (origin && !allowedOrigins.includes(origin)) {
    return Response.json({ error: "origin_not_allowed" }, { status: 403 });
  }
  if (req.method === "OPTIONS") {
    return new Response(null, { status: 204, headers: cors });
  }
  if (req.method !== "GET") {
    return Response.json({ error: "method_not_allowed" }, { status: 405, headers: cors });
  }
  // Supabase's Edge gateway verifies the caller JWT (verify_jwt=true).
  // This handler only checks header presence for defense in depth; it does not
  // claim to cryptographically validate a JWT itself.
  const authorization = req.headers.get("authorization");
  if (!authorization?.startsWith("Bearer ") || authorization.length <= 7) {
    return Response.json({ error: "unauthorized" }, { status: 401, headers: cors });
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
  }, { headers: { ...cors, "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff" } });
}
