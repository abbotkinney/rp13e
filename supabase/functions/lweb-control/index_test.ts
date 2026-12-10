import { assertEquals } from "jsr:@std/assert@1.0.14";
import { handlerForTest } from "./test_support.ts";

Deno.test("control endpoint is read-only and keeps enrollment closed", async () => {
  const response = await handlerForTest(new Request("https://example.invalid/lweb-control", {
    method: "GET",
    headers: { authorization: "Bearer test-jwt" },
  }));
  assertEquals(response.status, 200);
  const body = await response.json();
  assertEquals(body.enrollment_enabled, false);
  assertEquals(body.public_channels_enabled, false);
  assertEquals(body.guarantees.relay_ack_is_not_peer_ack, true);
});
