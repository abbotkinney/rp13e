/** RP-13E anycast action adapter. Schema selects profile; bytes never guess. */
export function parseActionArgs(senderId, tplId, btnId, args, schemas) {
  if (!Number.isInteger(senderId) || senderId < 0x0001 || senderId > 0xFEFF)
    throw new Error("DROP_BAD_ID");
  if (!Number.isInteger(tplId) || tplId < 0 || tplId > 255
      || !Number.isInteger(btnId) || btnId < 0 || btnId > 255
      || !(args instanceof Uint8Array) || args.length !== 8)
    throw new Error("INVALID_ACTION");
  const profile = schemas.get(`${tplId}:${btnId}`);
  if (!profile) throw new Error("DROP_PREREQ_MISMATCH");
  if (profile === "opaque-arg-v1")
    return {kind:"opaque", senderId, tplId, btnId, opaqueArg:new Uint8Array(args)};
  if (profile !== "anycast-action-v1") throw new Error("INVALID_PROFILE");
  const destination = (args[0] << 8) | args[1];
  if (destination < 0xFF00 || destination > 0xFFFE) throw new Error("DROP_BAD_ID");
  return {kind:"anycast", senderId, tplId, btnId, destination, subArg:new Uint8Array(args.slice(2))};
}

export function routeAnycast(action, handlers, relayEligible) {
  if (!action || action.kind !== "anycast") throw new Error("INVALID_PROFILE");
  if (handlers.has(action.destination)) return "local-handler";
  return relayEligible ? "forward-unchanged" : "drop-prereq-mismatch";
}
