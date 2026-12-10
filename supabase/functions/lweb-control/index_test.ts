import { assertEquals } from "jsr:@std/assert@1.0.14";
import { handleLwebControl } from "./handler.ts";

Deno.test("control endpoint advertises closed enrollment and read-only capabilities", async () => {
  const response = handleLwebControl(new Request("https://example.invalid/lweb-control", {
    method: "GET",
    headers: { authorization: "Bearer test-jwt" },
  }));
  assertEquals(response.status, 200);
  const body = await response.json();
  assertEquals(body.enrollment_enabled, false);
  assertEquals(body.public_channels_enabled, false);
  assertEquals(body.guarantees.relay_ack_is_not_peer_ack, true);
});

Deno.test("control endpoint rejects missing bearer token", () => {
  const response = handleLwebControl(new Request("https://example.invalid/lweb-control"));
  assertEquals(response.status, 401);
});

Deno.test("control endpoint rejects unlisted browser origin", () => {
  const response = handleLwebControl(new Request("https://example.invalid/lweb-control", {
    headers: { origin: "https://attacker.invalid" },
  }), ["https://venice.example"]);
  assertEquals(response.status, 403);
});
