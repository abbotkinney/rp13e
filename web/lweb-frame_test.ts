import { assertEquals, assertThrows } from "jsr:@std/assert@1.0.14";
import { validateRelayedFrame } from "./lweb-frame.ts";

Deno.test("accepts exactly one 19-byte x256 frame", () => {
  const wire_hex = "00".repeat(19);
  assertEquals(validateRelayedFrame({ sender_node_id: 1, receiver_node_id: null, wire_hex }).wire_hex, wire_hex);
});

Deno.test("rejects wrong frame length", () => {
  assertThrows(() => validateRelayedFrame({ sender_node_id: 1, receiver_node_id: null, wire_hex: "00".repeat(13) }));
});

Deno.test("rejects invalid node IDs", () => {
  assertThrows(() => validateRelayedFrame({ sender_node_id: 0, receiver_node_id: null, wire_hex: "00".repeat(19) }));
});

Deno.test("rejects malformed hex", () => {
  assertThrows(() => validateRelayedFrame({ sender_node_id: 1, receiver_node_id: null, wire_hex: "zz".repeat(19) }));
});
