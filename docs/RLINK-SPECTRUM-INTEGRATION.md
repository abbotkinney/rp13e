# R-LINK Spectrum Intelligence Integration

**Status:** new architecture built around the existing Venice Bridge airtime gate. This is not a completed RF spectrum analyzer.

## What was found

No source file named Spectrum Manager exists in the inspected Venice Bridge main-branch tree, and no RF/spectrum implementation appeared in the inspected Venice Oracle main-branch tree. The closest relevant implementation is the preserved `lora_link/src/gate.rs` module. It includes:

- LoRa airtime estimation using spreading factor, bandwidth, coding rate assumptions, preamble and payload size;
- priority classes (SOS, ACK, status, chat);
- token-bucket airtime budgets and reserved capacity;
- a maximum-airtime guard;
- unit tests for airtime estimates, priority behavior and bandwidth effects.

This is useful work and should be adapted as an airtime-budget policy provider. It is not a spectrum manager: it does not scan the spectrum, detect interference, prove radio tuning range, select legally available channels, or manage multiple transceiver front ends.

Chirp Bridge's `cb-router/src/tables.rs` and PWA band selector provide labels such as 433M, 868M, 915M, 2.4G, 5G and 6G. Those are UI/protocol labels, not hardware capabilities or legal channel plans. The PWA waterfall is a visualization, not proof of an RF spectrum analyzer.

## R-LINK spectrum subsystem responsibilities

1. **Capability inventory:** record hardware-supported bands, modulation families, bandwidths, TX/RX capability, antenna/front-end identity and driver limits as supplied by trusted hardware adapters.
2. **Regulatory profile:** load a jurisdiction- and device-specific policy from a maintained source. Unknown or missing profile means transmit-disabled. Do not hardcode a universal band plan.
3. **Channel observations:** collect only what the hardware can actually measure: channel busy indication, RSSI samples, noise floor, SNR, packet error ratio and observation age.
4. **Airtime accounting:** adapt the Venice Bridge Gate into a pluggable per-interface airtime estimator and budget. If the underlying stack owns duty-cycle or dwell enforcement, consume its reported status rather than applying a duplicate scheduler.
5. **Link adaptation advice:** provide candidate SF/BW/CR/channel suggestions to an authorized radio controller. The controller validates hardware and regulatory constraints before changing settings.
6. **Spectrum map:** represent observations and availability with confidence, timestamp, source and expiry. Do not label an unmeasured channel "clear".
7. **Cross-band transport selection:** compare available adapters and choose a route; do not imply that one radio can simultaneously bridge bands without the necessary hardware/front ends.

## MAC ownership integration

- Meshtastic: Meshtastic owns LoRa channel access; R-LINK observes reported link metrics and submits application packets through its API.
- LoRaWAN: LoRaWAN MAC/network server owns channel access and scheduling.
- Reticulum/RNode: Reticulum owns network/link scheduling behavior; RNode is the radio interface. R-LINK consumes its packet and link metadata.
- Direct SX126x: R-LINK may use a direct-radio MAC only when no other stack owns the interface.
- Wi-Fi/Ethernet: OS/network stack owns medium access; R-LINK does route selection above it.

## Safety and correctness

The copied Venice Bridge Gate has comments describing some US regulatory assumptions as unverified. Those constants are preserved only as historical project reference. They are not approved configuration. The R-LINK runtime must fail closed unless the selected radio profile has explicit jurisdiction, hardware, power, antenna, channel, bandwidth, duty/dwell and authorization metadata.

Spectrum sensing is not permission to transmit. RSSI is not a reliable standalone measure of channel occupancy. A spectrum observation expires and must carry provenance and confidence.
