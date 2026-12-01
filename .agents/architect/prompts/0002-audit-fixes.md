# Prompt 0002: Audit fixes (security + bugs)
Status: done
Branch: prompt/0002-audit-fixes
Opened: 2026-12-01

## Original prompt
"search for mistakes and problems inside my project" -> audit in notes/audit-2026-12-01.md. The human approved fixing
all of S1, S2 and B1-B8.

## Plan
1. backend (be, big): S1/S2 local-API hardening + contract baseline, plus B1, B2, B4, B8.
   - Per-launch token: `create_app(..., auth_token=None)` generates `secrets.token_urlsafe(32)` when None and exposes it
     as `app.state.auth_token` / `runtime.auth_token`. Every `/api/*` request requires header `X-Prompter-Token`
     (401 otherwise); `/ws` requires query `?token=` (close 4401 otherwise) and rejects a non-local Origin. Static files
     stay public. TrustedHost: `127.0.0.1`, `localhost` (plus `testserver` for TestClient).
   - Masked keys: state/config responses return API keys (gemini, openai, anthropic, remote_whisper) as `""` when unset
     or `"••••" + last4` when set; `PUT /api/config` ignores a key value equal to its current masked form (so a
     client echoing the state back changes nothing) and an explicit `""` clears the key.
   - Contract: write `.agents/contracts/openapi.yaml` (generated from `app.openapi()` and committed), including the token
     header, the 401, and the masking rule in the descriptions.
   - B1: per-stream ownership: `_run_chat_stream`'s finally clears state only if `active_chat_message_id` is still its
     own id; cancel does not reset `chat_streaming` (the stream thread does, once it stops).
   - B2: atomic `save` (temp file + `os.replace`); `load` survives invalid JSON (rename to `config.json.corrupt-<ts>`,
     log, use defaults).
   - B4: regenerate reuses the existing user turn: it doesn't append a duplicate user message, and the history excludes
     the regenerated pair.
   - B8: `load_api_key` searches only the exe dir (frozen) and the repo root; never cwd parents.
2. frontend (fe, medium, parallel with 1): B3 (rebuild live hints from state `responses` on load; live hints do not
   toggle `generating`), B5 (badge = AI responder status; others in a per-component status map), B6 (`main.py`: fail
   fast with a clear error if uvicorn does not start; fall back to a free port if `--port` is busy), B7 (confirm
   before clearing the session).
3. frontend (fe, after the contract is approved): `main.py` opens the `?token=` URL; the client reads the token from
   the URL into sessionStorage, sends `X-Prompter-Token` on every fetch (including upload and export) and `?token=`
   on the WS; the Settings key fields show the masked value and send a key only when the user edits it.
4. architect-ops: update the e2e tests for the token; run the full suite.

## Summary
Security: per-launch X-Prompter-Token on /api/*, WS token and local-Origin check, TrustedHost (127.0.0.1/localhost),
API keys masked in client config with echo-ignore and ""-clears; contract baseline .agents/contracts/openapi.yaml
(approved at 392a6d7) (be-0001, fe-0003). Bugs: B1 chat cancel race, B2 atomic config save + corrupt-file recovery,
B4 regenerate reuses the user turn, B8 no cwd keys.py (be-0002); B3 live hints persist in the feed, B5 per-component
statuses, B6 startup failure handling + port fallback, B7 clear-session confirm (fe-0002); e2e tests use the token
(ops-0002). Full suite at 3a3188f: syntax 70, backend 93, frontend 76 + build, e2e 13 - all pass.
Follow-up: accept-then-close(4401) on the WS so the client's 4401 branch is reachable.
