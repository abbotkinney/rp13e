# SRR-1 ESP32-S3 trust-anchor and anti-rollback plan

## Current state

The ESP-IDF adapter can verify Ed25519 detached signatures when a 32-byte trusted public key is supplied to `srr1_espidf_set_trusted_public_key()`. The qualification firmware uses only the public RFC 8032 test vector, checks valid/modified/missing-key cases, then clears the test key. It does not provision or persist a production key.

Manifest flash storage remains disabled by default. No production key, Secure Boot configuration, flash-encryption configuration, eFuse write or irreversible device setting is applied.

## Proposed production trust chain

1. **Firmware root:** use ESP32-S3 Secure Boot v2 with RSA-3072/RSA-PSS to authenticate the bootloader and application. The eFuse stores the SHA-256 digest of the Secure Boot public key. Keep the signing private key off-device and out of the repository.
2. **Flash protection:** pair Secure Boot with flash encryption in the appropriate release configuration. Espressif warns that Secure Boot without flash encryption can leave a time-of-check/time-of-use exposure if flash contents are swapped after verification. Flash encryption is not itself an authenticity mechanism for arbitrary data partitions.
3. **Manifest signer:** embed the approved Ed25519 manifest public key (or a bounded key set) in the signed application image, or load it only from a separately authenticated trust-store update. Do not accept a key supplied by the manifest being verified.
4. **Key rotation:** the currently trusted key authorizes the next key set, including key IDs, validity interval, sequence and revocation state. A rotation is committed only after verification by the existing trust root and a local policy check. Firmware-level root rotation remains a signed firmware update.
5. **Manifest sequence:** dual-slot sequence checks protect against interrupted updates and ordinary replay while the newest slot remains present. They do not prevent an attacker from restoring an older complete flash image. Production anti-rollback therefore needs a non-rollbackable anchor. ESP-IDF app `secure_version` is an eFuse-backed firmware rollback mechanism, not a general-purpose per-manifest counter. Do not claim it protects dictionary sequence numbers. Evaluate a secure element monotonic counter or an explicitly bounded eFuse counter scheme before enabling offline manifest installation.

## Required qualification before enabling storage

- Confirm exact XIAO ESP32-S3 B2B board revision, module flash size/mode, existing RP-13 bootloader, partition table and data that must be preserved.
- Build and inspect signed firmware images without flashing.
- Review Secure Boot v2 key generation, signing, eFuse digest slots, recovery path and key-revocation strategy.
- Review flash encryption mode, UART download restrictions, recovery/update procedure and NVS/data partition treatment.
- Decide how the manifest public key is authenticated and rotated.
- Decide what protects the manifest sequence from full-flash rollback.
- Run physical dual-slot, brownout, power-cut, read-back, wear and recovery tests on a sacrificial board first.
- Keep SX1262, GPIO38, OTA, enrollment and actuator dispatch out of this qualification image.

## Irreversible-action boundary

Secure Boot enablement, flash-encryption release mode, eFuse key programming/revocation and UART ROM download restrictions can be irreversible or can make recovery substantially harder. They must not be enabled by a normal build, CI workflow or unattended tool action. Require a separate, explicit user authorization after the board identity, current firmware/data backup and recovery plan have been verified.

## References

- ESP-IDF ESP32-S3 Secure Boot v2: https://docs.espressif.com/projects/esp-idf/en/v5.3/esp32s3/security/secure-boot-v2.html
- ESP-IDF ESP32-S3 flash encryption: https://docs.espressif.com/projects/esp-idf/en/v5.3/esp32s3/security/flash-encryption.html
- ESP-IDF ESP32-S3 anti-rollback configuration: https://docs.espressif.com/projects/esp-idf/en/v5.3/esp32s3/api-reference/kconfig.html
