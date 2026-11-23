# Backend Startup Digest
- **approved_contract_sha:** `null`
- **latest_codegen_sha:** `null`
- **Unreviewed Changes:** `0/3` (4th forces `AWAITING_REVIEW`)

## Assigned Tasks
- `T-060` [ready] (`backend/prompt-profiles`): Add Prompt Profiles (technical-interview, student, and custom profiles) to AppConfig and ServerRuntime
  - Target / Integrate: `src/backend/core/config.py`
  - Target / Integrate: `src/backend/server/schemas.py`
  - Target / Integrate: `src/backend/server/app.py`
  - Target / Integrate: `tests/backend/test_core.py`
  - Target / Integrate: `tests/backend/test_server.py`
  - Acceptance: In src/backend/core/config.py, define DEFAULT_STUDENT_INTERVIEW_PROMPT and DEFAULT_STUDENT_CHAT_PROMPT (clear, structured Ukrainian instructions for lectures/classes/studying with step-by-step explanations, definitions, academic problem solving, and LaTeX/code formatting), plus BUILTIN_PROMPT_PROFILES containing two built-in profiles: 'technical-interview' (name: 'Технічна співбесіда', is_builtin: True) and 'student' (name: 'Студент / Навчання', is_builtin: True).
  - Acceptance: Add normalize_prompt_profiles(raw) and fields active_prompt_profile_id: str = 'technical-interview' and prompt_profiles: list[dict[str, Any]] to AppConfig (each profile dict has keys: id, name, description, interview_system_prompt, chat_system_prompt, is_builtin). Ensure built-in profiles are always present when loading older config.json files, and preserve custom profiles and user edits.
  - Acceptance: In src/backend/server/schemas.py, add PromptProfileSchema and add active_prompt_profile_id: str | None = None and prompt_profiles: list[PromptProfileSchema] | None = None to ConfigUpdateRequest.
  - Acceptance: In src/backend/server/app.py (BackendController.update_config), handle prompt_profiles and active_prompt_profile_id updates: normalize profiles, and when active_prompt_profile_id changes (or the active profile is updated without explicit interview_system_prompt/chat_system_prompt overrides), sync self.config.interview_system_prompt, self.config.chat_system_prompt, and self.responder.system_prompt / self.responder.chat_system_prompt immediately.
  - Acceptance: Add unit tests in tests/backend/test_core.py and tests/backend/test_server.py covering built-in profiles, custom profile creation/persistence, active_prompt_profile_id switching via PUT /api/config, and live responder prompt updates; verify python -m unittest discover -s tests/backend passes.
  - Acceptance: Register as Big in .agents/backend/changes.yaml and exit with AWAITING_REVIEW.

## Flagged Changes (Fix Required)
- None

## Open Frontend Disputes (Respond Same Session)
- None

## Active Architect Rulings
- None

## Correction Requests Targeting Backend
- None
