// Exposes the pure handler only to Deno tests. Production requests still pass through Supabase JWT verification.
export async function handlerForTest(req: Request): Promise<Response> {
  if (req.method === "OPTIONS") return new Response("ok");
  if (req.method !== "GET") return Response.json({ error: "method_not_allowed" }, { status: 405 });
  if (!req.headers.get("authorization")?.startsWith("Bearer ")) {
    return Response.json({ error: "unauthorized" }, { status: 401 });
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
  });
}
