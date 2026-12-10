/** RP13E x256 transport boundary. This codec validates shape only; receivers must still verify the RP13E MAC, replay counter, manifest, and current identity/revocation state. */
export const RP13E_X256_FRAME_BYTES = 19;
const HEX = /^[0-9a-fA-F]+$/;

export type RelayedFrame = {
  sender_node_id: number;
  receiver_node_id: number | null;
  wire_hex: string;
};

export function validateRelayedFrame(value: unknown): RelayedFrame {
  if (!value || typeof value !== "object") throw new TypeError("frame payload must be an object");
  const row = value as Record<string, unknown>;
  const sender = row.sender_node_id;
  const receiver = row.receiver_node_id;
  const wire = row.wire_hex;
  if (!Number.isInteger(sender) || (sender as number) < 1 || (sender as number) > 0xfeff) {
    throw new TypeError("sender_node_id is outside the L-Web node ID range");
  }
  if (receiver !== null && (!Number.isInteger(receiver) || (receiver as number) < 1 || (receiver as number) > 0xfeff)) {
    throw new TypeError("receiver_node_id must be null or a valid L-Web node ID");
  }
  if (typeof wire !== "string" || wire.length !== RP13E_X256_FRAME_BYTES * 2 || !HEX.test(wire)) {
    throw new TypeError("wire_hex must encode exactly one 19-byte RP13E x256 frame");
  }
  return { sender_node_id: sender as number, receiver_node_id: receiver as number | null, wire_hex: wire.toLowerCase() };
}
