# Backend Startup Digest
- **approved_contract_sha:** `null`
- **latest_codegen_sha:** `null`
- **Unreviewed Changes:** `0/3` (4th forces `AWAITING_REVIEW`)

## Assigned Tasks
- `T-065` [ready] (`backend/api-keys-and-claude-responder`): Add API key management in AppConfig and Claude AI responder provider
  - Target / Integrate: `requirements.txt`
  - Target / Integrate: `src/backend/core/config.py`
  - Target / Integrate: `src/backend/providers/claude.py`
  - Target / Integrate: `src/backend/providers/__init__.py`
  - Target / Integrate: `src/backend/server/schemas.py`
  - Target / Integrate: `src/backend/server/app.py`
  - Target / Integrate: `tests/backend/test_core.py`
  - Target / Integrate: `tests/backend/test_providers.py`
  - Target / Integrate: `tests/backend/test_server.py`
  - Acceptance: Add anthropic to requirements.txt.
  - Acceptance: In src/backend/core/config.py, add AVAILABLE_CLAUDE_MODELS and DEFAULT_CLAUDE_RESPONDER_MODELS (e.g. 'claude-sonnet-4-5', 'claude-opus-4-1', 'claude-haiku-4-5'). Extend AppConfig with gemini_api_key: str = '', openai_api_key: str = '', anthropic_api_key: str = '', responder_provider: str = 'gemini' ('gemini'|'claude'), and claude_responder_models: tuple[str, ...] = DEFAULT_CLAUDE_RESPONDER_MODELS (with normalization in __post_init__/from_dict/to_dict).
  - Acceptance: Create src/backend/providers/claude.py implementing ClaudeResponder matching ResponderProvider and GeminiResponder's runtime methods (set_active_model, set_auto_respond, update_response_interval, clear_response, request_manual_response, generate_response, stream_response, send_chat_message_stream with cancel_event, system_prompt, transcript_context, and context_files text/image/PDF attachments). Resolve API key from explicit api_key, else load_api_key('ANTHROPIC_API_KEY', 'ANTHROPIC_API_KEY').
  - Acceptance: In src/backend/providers/__init__.py, add create_responder(provider=None, config=None, log_manager=None, event_bus=None) supporting 'gemini' and 'claude' (using cfg.gemini_api_key / cfg.anthropic_api_key if non-empty, else falling back to load_api_key). Update create_transcriber() so 'gemini' and 'openai' modes pass cfg.gemini_api_key / cfg.openai_api_key when non-empty (falling back to load_api_key).
  - Acceptance: In src/backend/server/schemas.py and src/backend/server/app.py, expose gemini_api_key, openai_api_key, anthropic_api_key, responder_provider, and claude_responder_models in ConfigUpdateRequest; expose available_claude_models in StateResponse; update _default_responder_factory() to use create_responder(); and in update_config(), recreate/reset self.responder when responder_provider, gemini_api_key, or anthropic_api_key changes, and include gemini_api_key / openai_api_key in _AUDIO_PIPELINE_RESTART_FIELDS.
  - Acceptance: Add unit tests with mocked Anthropic client in tests/backend/ covering AppConfig fields, ClaudeResponder streaming/chat/cancel, create_responder/create_transcriber key precedence, and ServerRuntime provider switching; verify python -m unittest discover -s tests/backend passes.
  - Acceptance: Register as Big in .agents/backend/changes.yaml and exit with AWAITING_REVIEW.

## Flagged Changes (Fix Required)
- None

## Open Frontend Disputes (Respond Same Session)
- None

## Active Architect Rulings
- None

## Correction Requests Targeting Backend
- None
