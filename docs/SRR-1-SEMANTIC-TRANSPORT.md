# SRR-1 semantic bundle and transport contract

## Canonical compact bundle (SRB1)

All integers are unsigned big-endian. The 16-byte header is: magic `SRB1`; schema major 1; schema minor 0; definition count u16; total byte length u32; four reserved zero bytes. Each definition is exactly 12 bytes: definition ID u16 (nonzero), kind u8, flags u8, and four u16 fields (a,b,c,d). Definition IDs are a separate semantic namespace and never opcodes.

Kinds: 1 sensor; 2 action; 3 transition (a=state ID, b=event ID, c=next-state ID, d=action ID); 4 handler (a=action ID, b=capability ID, c=local handler ID). Unknown kinds, duplicate/zero IDs, invalid required fields, reserved-byte changes, inconsistent total lengths and more than 128 records are rejected. The embedded parser reads the header and each record through a read-at callback; it does not require the entire payload in RAM. It materializes bounded definition storage plus transition and action/capability lookup indexes. Handler IDs are references to locally installed handlers only.

## Transport adapter contract

The generic transport interface exposes send and receive frame callbacks. Frame type 0x01 carries the fixed SRH1 hello; frame type 0x02 carries a u32 byte offset, u16 payload length and exact payload bytes. The node sender can emit its hello and stream a revalidated active manifest through this interface. The adapter rejects truncation and inconsistent lengths. The receiver enforces contiguous offsets and exact total length. The journal-backed flash sink writes into the inactive slot in aligned chunks, hashes and CRCs incrementally, verifies the signed sequence/digest after the final chunk, performs read-back validation and commits the marker last. It uses bounded RAM (one chunk plus a four-byte tail), not a full-manifest buffer. A concrete radio, TCP, serial or other link must implement frame-boundary preservation, timeouts, authenticated peer identity and session binding. No physical radio driver is enabled by this contract.

## Security boundary

The semantic bundle is data, not executable code. It cannot register callbacks, grant capabilities, change signer keys or authorize actions. Dispatch still resolves a local handler and consults local policy. Transport authentication is not supplied by the generic interface. The current semantic parser and transport frame codec are software-only building blocks; they do not constitute production enrollment or a radio test.
