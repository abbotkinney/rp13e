//! lora_link: the bridge between the phone mesh core and a Meshtastic LoRa node.
//!
//! No platform code, no globals, no dependencies. The phone's Bluetooth layer only
//! executes the `Action`s that `NodeLink` produces and feeds the results back in.
//!
//! - `wire`:      hand-written protobuf codec for the few Meshtastic messages we need
//! - `beacon`:    the 10-byte SOS beacon (and 4-byte ACK) that crosses LoRa
//! - `node_link`: Meshtastic Bluetooth session state machine (handshake, read/notify, send)
//! - `meshcore`:  MeshCore companion-protocol codec and Bluetooth session state machine
//! - `gate`:      what may go onto LoRa, and when (airtime budget per priority class)
//! - `ham`:       Ham Mode: plaintext callsign-identified frames, ID timer, no-bridging guard
//! - `kiss`:      KISS framing, AX.25 and APRS messages for ham radios behind a Bluetooth TNC

pub mod beacon;
pub mod gate;
pub mod ham;
pub mod kiss;
pub mod meshcore;
pub mod node_link;
pub mod wire;
