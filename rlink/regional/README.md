# RTile and capacity model

RTile is a project-defined metadata extension, not a LoRa or RP13 wire standard.
A 30×30-mile discovery square is covered by a 49×49 nominal 1-km grid. Parent
x/y use 6 bits each in a 2-byte aligned value; the upper four bits are reserved.
An optional 100-m child grid uses a 7-bit index 0..99. Region ID and profile
version are separate fields. Public maps should aggregate to parent tiles or
coarser; child precision is internal/opt-in only.

Only owner-authorized gateways may report observations. A heard node is not
enrolled or authorized. Capacity reports count observed node records and tiles,
not people, availability, qualified workers or coverage. The local-core
300–500 hypothesis is compared only against an operator-supplied measured tile
set. Area and density stay null until the boundary is measured.
