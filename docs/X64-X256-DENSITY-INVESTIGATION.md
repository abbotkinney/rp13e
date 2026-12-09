# RP-13E x256 Density Investigation

**Status:** proposal / verification plan only; not a normative wire amendment.  
**Branch:** `research/x64-x256-density`  
**Base:** `main` at `68089d66915dcc9d93f1b713555709d9eacba6ef` (2026-12-09 02:50:35Z).  
**Repository:** `abbotkinney/rp13e` only. RP-13 v1 implementation and wire files remain in `abbotkinney/RP13`.

## 1. Why this branch exists

This branch isolates the proposed RP-13E authenticated x256 density experiment from the RP-13E baseline and from RP-13 v1. The default `main` branch is unchanged. The RP-13 v1 x64 research is tracked separately in the `abbotkinney/RP13` repository under the same branch name.

The proposal must not be treated as implemented merely because the repository contains an Anycast profile, a table demo, or a security-peer-table design.

## 2. Current checked-in baseline

At the branch base, RP-13E contains:
- A draft containing the applicable Anycast ID and `0x22 WEB_ACTION` profile sections.
- A registry for opaque and Anycast action profiles.
- Interoperability requirements and a conformance matrix explicitly marked NOT RUN.
- A Python table-demo fixture generator. Its `tables.bin` is documented as provisional JSON, not a finalized RPEX binary format.
- A security peer-table design with multiplicative hashing, bounded probing, tombstones, and anti-downgrade requirements.

The repository does **not** currently contain a complete RP-13E 19-byte envelope specification, a production Gate 0 MAC implementation, a normative BLAKE2s-24 transcript, a cross-runtime runtime, or an x256 atom-bundle encoder/decoder. The security peer table is a design document, not a compiled C implementation.

## 3. Proposed x256 inner payload

The proposed arithmetic is:

- Existing `0x23 WEB_PATCH_EX` carries an eight-byte value field (64 bits).
- Reserve byte 5 for the `0xFF` profile sentinel.
- Reassign the remaining seven bytes (56 bits) as:
  - `variant_256`: 8 bits, values 0..255.
  - `atom_id_0`: 16 bits.
  - `atom_id_1`: 16 bits.
  - `atom_id_2`: 16 bits.

Thus `8 + 16 + 16 + 16 = 56` bits. This is a valid bit-budget proposal, not a byte-level protocol definition. It still needs canonical zero-padding rules, atom-ID zero/reserved behavior, dictionary identity, selector semantics, and exact profile dispatch.

This differs from RP-13 v1's candidate x64 encoding, which uses a 6-bit variant and three 14-bit atom IDs within the same 48-bit post-sentinel-and-version area. Do not copy the v1 encoding into this repository or assume the two payloads are wire-compatible.

## 4. Table-bound authentication and the “freed byte” claim

The proposal is to bind the anchor-table fingerprint, atom-dictionary fingerprint, expansion-table/profile fingerprint, context selector, and relevant peer/key epoch into Gate 0 authentication. If the receiver authenticates the exact local asset identities before decoding, the x256 payload may not need to spend an inner byte repeating a dictionary version.

This does **not** automatically make the byte safe to reuse. A complete normative design must specify:

1. The exact 19-byte envelope byte layout, including outer header, counter, inner frame, and tag.
2. The exact MAC algorithm and transcript (the BLAKE2s-24 name alone is insufficient).
3. Key derivation, key scope, key epoch, nonce/counter uniqueness, counter wrap behavior, replay window, and reset/persistence rules.
4. Which fields are authenticated: outer header, context selector, all 13 inner bytes, sender identity, asset fingerprints, profile ID/version, and any routing metadata.
5. How expected asset fingerprints are provisioned and updated; how peers recover from mismatched dictionaries/tables; and how mixed-version peers are handled.
6. Anti-downgrade behavior when a peer requires RP-13E but receives a 13-byte v1 frame.
7. Constant-time tag verification and failure behavior. No state mutation may occur before authentication and all prerequisite checks pass.
8. Whether dictionary version is authenticated as a distinct value or replaced by a cryptographic binding to an immutable dictionary hash/ID. CRC-32 is not authentication.

Until these decisions are written and independently tested, the “reclaimed byte” is only a hypothesis.

## 5. Proposed outer context selector

The writeup proposes using five outer-header bits as `ctx_sel = 0..31` to select one of 32 preinstalled expansion contexts. The current RP-13E repository does not define the outer-header bit allocation, so this is not yet a legal field in the checked-in wire contract.

Before adoption, specify reserved bits, version discrimination, context provisioning, authorization policy, MAC coverage, unknown-context rejection, and whether context selection changes the expected table/dictionary fingerprints. Context selection must never be guessed from unauthenticated bits.

## 6. Other optimization ideas (separate experiments)

- **Reverse capability pointers:** after authenticating the complete sender ID, consult a local policy for opcode, context, template, Anycast, and relay permissions. The multiplicative hash selects a starting bucket only; it is not an identity and does not guarantee a single probe.
- **256-entry dispatch:** a direct 256-element lookup indexed by the complete version/opcode octet may optimize dispatch. It needs invalid-version/opcode coverage and does not alter wire semantics.
- **4x4 Latin-square interleaving:** define the exact permutation and inverse, then test every 16-cell placement and burst-erasure pattern. It is a sender/receiver ordering transform, not cryptographic protection.
- **Transport independence:** UDP, LoRa, serial, and audio FSK need explicit adapter framing, synchronization, MTU/airtime, integrity/error detection, and loss behavior. The current repository does not demonstrate physical interoperability.

## 7. Required x256 verification

1. Freeze a byte-exact 19-byte envelope document before writing a decoder.
2. Freeze the inner 8-byte x256 profile and template-selected dispatch rule.
3. Define a canonical dictionary and expansion-table binary format, including ordering, lengths, byte order, and integrity coverage.
4. Implement two independent encoders/decoders (at minimum Python plus C99) from the same written specification.
5. Create golden vectors for variant 0, 1, 127, 128, and 255; atom IDs 1, 255, 256, 16,383, 16,384, and 65,535 where permitted; zero padding; invalid/noncanonical tuples; and dictionary/table mismatch.
6. Add authentication vectors for modified outer header, modified context, modified inner byte, wrong table hash, wrong dictionary hash, wrong profile version, bad tag, stale/replayed counter, counter wrap, key rotation, and downgrade.
7. Assert that all authentication or prerequisite failures leave peer/page/slot state unchanged.
8. Run the same vectors in Python, JS, C99, and ESP32 builds as applicable; record command output and commit SHA. Do not mark conformance PASS before this is done.

## 8. Inputs still needed

- The exact 19-byte RP-13E frame/envelope format already intended by the project, if one exists outside this repository.
- The actual cryptographic transcript and key/counter lifecycle intended for BLAKE2s-24.
- The current atom dictionary and RPEX table formats, or agreement to define them from scratch.
- A concrete x256 frame vector and expected expanded UI state.
- A decision on whether `variant_256` indexes one RPEX record, a 16-slot write-set, or a profile-specific behavior object.
- Test environment/toolchain access and the target ESP32 board for hardware build verification.

## 9. Status summary

| Item | Status |
|---|---|
| RP-13E Anycast action profile | Specified in current base |
| RP-13E table demo | Executable Python fixture demo; provisional formats |
| RP-13E security peer table | Design contract only |
| Full 19-byte RP-13E envelope | Not completely specified in this repository |
| BLAKE2s-24 transcript / key and counter lifecycle | Not specified here |
| x256 inner payload bit budget | Proposed arithmetic only |
| Table-bound MAC reclaiming dictionary-version byte | Unverified design hypothesis |
| 32 authenticated contexts | Proposal only |
| x256 runtime / vectors / cross-runtime conformance | Not implemented / not run |

This note is an isolated research record. It does not change the RP-13E normative or implementation baseline.
