# SRR-1 bounded streaming persistence

The slot header is exactly 116 bytes, serialized explicitly in network byte order (never as a native C struct). Offsets: 0-3 magic SRR1; 4-7 sequence; 8-11 payload length; 12-43 SHA-256 digest; 44-107 Ed25519 signature; 108-111 payload CRC-32; 112-115 aligned commit word. The big-endian value 0xA55AA55A is committed; erased 0xFFFFFFFF is uncommitted.

The signature message is exactly sequence_be32 || payload_length_be32 || digest_32. The verifier and incremental hash provider must use vetted platform crypto (for example ESP-IDF mbedTLS); portable core contains no cryptographic primitive.

Validation reads payload in fixed 256-byte chunks; final flash writes are padded with erased 0xFF bytes to a four-byte boundary and updates CRC-32 and digest without retaining the full manifest. Installation hashes the input incrementally, erases only the inactive slot, writes an uncommitted header and payload, flushes, performs full streaming read-back verification, then writes the aligned four-byte commit word last. The previous active slot is preserved. Storage I/O failures are distinct from invalid data and abort installation; a read error must never be treated as an empty slot. The storage adapter's flush must guarantee durability; flash adapters must enforce erase alignment and one-way programming.

A candidate sequence must be strictly greater than the loaded sequence. Dictionaries cannot authorize signer changes, code, handlers, opcodes or actuator execution. Executable opcode boundary remains 0x00-0x3F; semantic IDs remain separate.

Host tests use deterministic test-only hash/signature stubs. They are not cryptography. Production ESP32 integration must bind callbacks to vetted ESP-IDF crypto and remain disabled until reviewed and hardware-qualified.
