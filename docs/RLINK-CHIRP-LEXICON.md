# Chirp and Reverse-Pointing: Product Language

The technical term *chirp* has a useful everyday metaphor: a short, recognizable signal that says something meaningful and can be heard, answered, repeated or routed. The goal is to make the vocabulary memorable without obscuring what the network actually does.

## Suggested vocabulary

| Product word | Protocol meaning | User-facing explanation |
|---|---|---|
| **Chirp** | A bounded, typed message/event | A small signal with a purpose |
| **Chirplet** | A compact status or micro-event | A quick little update |
| **Chirpback** | A reply, acknowledgement or response event | The network heard you and answered |
| **Echo** | Delivery/receipt observation, explicitly scoped | A returned signal; not necessarily final delivery |
| **Perch** | A relay/cache/service-capable node | A nearby place where a signal or object can wait |
| **Roost** | A local group of cooperating nodes/services | Your nearby network |
| **Chorus** | A bounded multi-recipient publication | One signal heard by a group |
| **Songbook** | A versioned atom/dictionary/table bundle | The shared vocabulary that keeps signals compact |
| **Trail** | A learned route record | The path a chirp can take |
| **Backpointer** | A compact reference to a known reverse route, prior object or origin | A shortcut back to something already known |
| **Trailhead** | A known route origin or rendezvous service | Where a route or shared object starts |
| **Relay perch** | A node offering authenticated store-and-forward custody | A nearby node that can hold a message until it can move |

## The important distinction: chirp vs pointer

A chirp is the message/event. A pointer is a compact reference to an already-known thing. A backpointer is a reference that helps a receiver find a return path, origin, prior state or known object. A pointer represents a reference; it does not establish authorization or prove that a route is alive.

## Example phrases

- "Send a chirp" — publish a small event.
- "Chirpback received" — a peer or service replied.
- "Find a perch" — discover a nearby relay/cache.
- "Follow the trail" — use a learned route.
- "Backpoint to the source" — resolve a known return path.
- "Update the songbook" — synchronize dictionary/table versions.
- "The chirp is queued" — durable local custody, not delivery.
- "The chirp landed" — final destination receipt verified.

## Brand positioning

Chirp is the friendly, lightweight action; Bridge is the infrastructure that connects places and transports. Avoid claiming that every chirp is public, social or broadcast. Messages can be private, addressed, encrypted, local-only or service-directed according to their authenticated policy.

The pop-culture analogy is closer to a "tweet" in the sense of a memorable small signal, but R-LINK uses a network-event model rather than a social-media model. Chirps are protocol events, not necessarily public posts. A chirp may be a one-bit sensor change, a short text, a service request, a pointer to a large object, or a delivery receipt.
