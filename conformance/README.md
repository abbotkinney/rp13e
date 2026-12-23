# L-Web envelope conformance prototype

Transport-independent Python validator for the logical L-Web message envelope draft 0.1.

Run with Python 3.11 or newer:
python3 -m unittest discover -s conformance -p 'test_*.py' -v

No third-party packages are required.

Security boundary:
- Fails closed when no signature verifier is supplied.
- Cryptographic verification is injected because the RP13E normative authentication profile is not ratified here.
- Tests use a fake verifier only; they do not demonstrate cryptographic security.
- ReplayGuard is in-memory and test-only. Production replay state must be durable, atomic and scoped by authenticated principal plus key epoch.
- Human approval is independently checked by an injected verifier, not by trusting a payload boolean.
- This module does not execute commands, access networks or modify machine state.

Status: prototype only. Not connected to Hark MCP or Supabase Realtime; not a normative RP13E wire format.
