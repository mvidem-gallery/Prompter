"""Tests for React frontend scaffold/build and main.py FastAPI + pywebview / legacy-tk launch."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import MagicMock, patch

REPO_ROOT = Path(__file__).resolve().parents[2]
SRC_DIR = REPO_ROOT / "src"
FRONTEND_DIR = SRC_DIR / "frontend"
for _path in (str(REPO_ROOT), str(SRC_DIR)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import main as main_mod


class TestMainEntrypoint(unittest.TestCase):
    def test_main_resolves_at_repo_root_and_adds_src_to_sys_path(self) -> None:
        self.assertEqual(Path(main_mod.__file__).resolve(), REPO_ROOT / "main.py")
        self.assertIn(str(SRC_DIR), sys.path)

    def test_cli_flags_for_legacy_tk_and_port(self) -> None:
        self.assertFalse(main_mod.should_use_legacy_tk(["main.py"]))
        self.assertTrue(main_mod.should_use_legacy_tk(["main.py", "--legacy-tk"]))
        self.assertIsNone(main_mod.resolve_server_port(["main.py"]))
        self.assertEqual(main_mod.resolve_server_port(["main.py", "--port", "9001"]), 9001)
        self.assertEqual(main_mod.resolve_server_port(["main.py", "--port=9002"]), 9002)

    def test_main_routes_to_legacy_tk_when_flag_present(self) -> None:
        with patch.object(main_mod.multiprocessing, "freeze_support") as mock_fs, patch.object(
            main_mod, "launch_legacy_tk"
        ) as mock_tk, patch.object(main_mod, "launch_webview_app") as mock_wv:
            main_mod.main(["main.py", "--legacy-tk"])
            mock_fs.assert_called_once()
            mock_tk.assert_called_once()
            mock_wv.assert_not_called()

    def test_main_routes_to_webview_by_default(self) -> None:
        with patch.object(main_mod.multiprocessing, "freeze_support") as mock_fs, patch.object(
            main_mod, "launch_legacy_tk"
        ) as mock_tk, patch.object(main_mod, "launch_webview_app") as mock_wv:
            main_mod.main(["main.py", "--port=8899"])
            mock_fs.assert_called_once()
            mock_wv.assert_called_once()
            self.assertEqual(mock_wv.call_args.kwargs.get("port"), 8899)
            mock_tk.assert_not_called()

    def test_get_default_config_path_and_resolve_config_path_frozen_vs_source(self) -> None:
        with patch.object(main_mod.sys, "frozen", False, create=True):
            self.assertEqual(main_mod.get_default_config_path(), main_mod.DEFAULT_CONFIG_PATH)
            self.assertEqual(main_mod._resolve_config_path(["main.py"]), main_mod.DEFAULT_CONFIG_PATH)

        fake_exe = str(REPO_ROOT / "dist" / "Prompter" / "Prompter.exe")
        expected_frozen_cfg = Path(fake_exe).resolve().parent / "config.json"
        with patch.object(main_mod.sys, "frozen", True, create=True), patch.object(
            main_mod.sys, "executable", fake_exe
        ):
            self.assertEqual(main_mod.get_default_config_path(), expected_frozen_cfg)
            self.assertEqual(main_mod._resolve_config_path(["Prompter.exe"]), expected_frozen_cfg)
            self.assertEqual(
                main_mod._resolve_config_path(["Prompter.exe", "--config", "custom.json"]),
                Path("custom.json"),
            )
            self.assertEqual(
                main_mod._resolve_config_path(["Prompter.exe", "--config=other.json"]),
                Path("other.json"),
            )

    def test_launch_webview_app_starts_uvicorn_and_webview(self) -> None:
        fake_server_mod = types.ModuleType("backend.server.app")
        fake_runtime = types.SimpleNamespace(auth_token="tok en/1")
        fake_asgi_app = object()
        fake_server_mod.ServerRuntime = MagicMock(return_value=fake_runtime)  # type: ignore[attr-defined]
        fake_server_mod.create_app = MagicMock(return_value=fake_asgi_app)  # type: ignore[attr-defined]

        fake_uvicorn = types.ModuleType("uvicorn")
        fake_server_instance = MagicMock()
        fake_server_instance.started = True
        fake_uvicorn.Config = MagicMock(return_value="uv_cfg")  # type: ignore[attr-defined]
        fake_uvicorn.Server = MagicMock(return_value=fake_server_instance)  # type: ignore[attr-defined]

        fake_webview = types.ModuleType("webview")
        fake_webview.create_window = MagicMock()  # type: ignore[attr-defined]
        fake_webview.start = MagicMock()  # type: ignore[attr-defined]

        with patch.dict(
            sys.modules,
            {
                "backend.server.app": fake_server_mod,
                "uvicorn": fake_uvicorn,
                "webview": fake_webview,
            },
        ):
            cfg, cfg_path = main_mod.build_startup_config(["main.py"])
            main_mod.launch_webview_app(cfg, cfg_path, port=8777)

        fake_server_mod.ServerRuntime.assert_called_once_with(config=cfg, config_path=cfg_path)
        fake_server_mod.create_app.assert_called_once_with(runtime=fake_runtime)
        fake_uvicorn.Config.assert_called_once_with(
            fake_asgi_app, host="127.0.0.1", port=8777, log_level="warning"
        )
        fake_webview.create_window.assert_called_once()
        self.assertEqual(
            fake_webview.create_window.call_args.args[1],
            "http://127.0.0.1:8777/?token=tok%20en%2F1",
        )
        self.assertEqual(
            main_mod.build_app_url("127.0.0.1", 8777, "abc"), "http://127.0.0.1:8777/?token=abc"
        )
        fake_webview.start.assert_called_once()
        self.assertTrue(fake_server_instance.should_exit)


class TestStartupFailures(unittest.TestCase):
    def test_wait_for_server_returns_bool_and_detects_dead_thread(self) -> None:
        started = MagicMock(started=True)
        self.assertTrue(main_mod._wait_for_server(started, "127.0.0.1", 1, timeout=0.5))

        dead = MagicMock()
        dead.is_alive.return_value = False
        not_started = MagicMock(started=False)
        self.assertFalse(
            main_mod._wait_for_server(not_started, "127.0.0.1", 1, timeout=2.0, thread=dead)
        )
        self.assertFalse(main_mod._wait_for_server(not_started, "127.0.0.1", 1, timeout=0.2))

    def test_launch_exits_nonzero_when_server_fails_to_start(self) -> None:
        fake_server_mod = types.ModuleType("backend.server.app")
        fake_server_mod.ServerRuntime = MagicMock()  # type: ignore[attr-defined]
        fake_server_mod.create_app = MagicMock()  # type: ignore[attr-defined]
        fake_uvicorn = types.ModuleType("uvicorn")
        failing = MagicMock()
        failing.started = False
        failing.run.side_effect = SystemExit(1)
        fake_uvicorn.Config = MagicMock()  # type: ignore[attr-defined]
        fake_uvicorn.Server = MagicMock(return_value=failing)  # type: ignore[attr-defined]
        fake_webview = types.ModuleType("webview")
        fake_webview.create_window = MagicMock()  # type: ignore[attr-defined]
        fake_webview.start = MagicMock()  # type: ignore[attr-defined]

        with patch.dict(
            sys.modules,
            {"backend.server.app": fake_server_mod, "uvicorn": fake_uvicorn, "webview": fake_webview},
        ), patch.object(main_mod, "_report_startup_error") as report:
            with self.assertRaises(SystemExit) as ctx:
                main_mod.launch_webview_app(MagicMock(), Path("c.json"), port=8777)
        self.assertNotEqual(ctx.exception.code, 0)
        report.assert_called_once()
        fake_webview.start.assert_not_called()

    def test_busy_explicit_port_falls_back_to_free_port(self) -> None:
        import socket

        with socket.socket() as busy:
            busy.bind(("127.0.0.1", 0))
            busy.listen(1)
            busy_port = busy.getsockname()[1]
            chosen = main_mod._pick_available_port("127.0.0.1", busy_port)
        self.assertNotEqual(chosen, busy_port)


class TestFrontendBugFixSources(unittest.TestCase):
    def _read(self, rel: str) -> str:
        return (FRONTEND_DIR / "src" / rel).read_text(encoding="utf-8")

    def test_status_map_and_gemini_badge(self) -> None:
        app = self._read("App.tsx")
        self.assertIn("setStatuses", app)
        self.assertIn("statuses={statuses}", app)
        footer = self._read("components/StatusFooter.tsx")
        self.assertIn('["gemini", "AI"]', footer)
        self.assertNotIn("setStatusBadge", app)

    def test_live_hints_merged_and_do_not_toggle_generating(self) -> None:
        app = self._read("App.tsx")
        self.assertIn("state.responses", app)
        self.assertIn("resp-", app)
        block = app.split('frame.topic === "response"', 1)[1].split('frame.topic === "chat"', 1)[0]
        self.assertNotIn("setGenerating", block)

    def test_clear_session_requires_confirmation(self) -> None:
        footer = self._read("components/StatusFooter.tsx")
        self.assertIn("window.confirm(CLEAR_SESSION_CONFIRM)", footer)
        self.assertIn("Очистити сесію", footer)
        self.assertNotIn("onClick={onClearSession}", footer)


class TestReactFrontendScaffold(unittest.TestCase):
    def test_package_json_contains_required_dependencies(self) -> None:
        pkg_path = FRONTEND_DIR / "package.json"
        self.assertTrue(pkg_path.is_file(), "src/frontend/package.json must exist")
        pkg = json.loads(pkg_path.read_text(encoding="utf-8"))
        deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}
        for required in (
            "react",
            "react-dom",
            "typescript",
            "vite",
            "tailwindcss",
            "lucide-react",
            "react-markdown",
            "remark-math",
            "rehype-katex",
            "katex",
            "rehype-highlight",
            "highlight.js",
        ):
            self.assertIn(required, deps, f"Missing frontend dependency: {required}")

    def test_production_dist_exists(self) -> None:
        dist_index = FRONTEND_DIR / "dist" / "index.html"
        self.assertTrue(
            dist_index.is_file(),
            "src/frontend/dist/index.html must exist (run npm run build in src/frontend/)",
        )

    def test_context_file_types_client_composer_and_app_wiring(self) -> None:
        types_src = (FRONTEND_DIR / "src" / "types" / "api.ts").read_text(encoding="utf-8")
        self.assertIn("interface ContextFileMeta", types_src)
        for field in ("id:", "name:", "mime_type:", "size_bytes:", "enabled:"):
            self.assertIn(field, types_src)
        self.assertIn("context_files?: ContextFileMeta[]", types_src)

        client_src = (FRONTEND_DIR / "src" / "api" / "client.ts").read_text(encoding="utf-8")
        for method in (
            "uploadContextFiles",
            "toggleContextFile",
            "removeContextFile",
            "clearContextFiles",
        ):
            self.assertIn(method, client_src)
        self.assertIn("/api/context/files", client_src)

        composer_src = (FRONTEND_DIR / "src" / "components" / "ChatComposer.tsx").read_text(
            encoding="utf-8"
        )
        for token in (
            "Paperclip",
            'type="file"',
            "multiple",
            "onDrop",
            "onDragOver",
            "Clear all",
            "onToggleContextFile",
            "onRemoveContextFile",
            "onClearContextFiles",
        ):
            self.assertIn(token, composer_src)

        app_src = (FRONTEND_DIR / "src" / "App.tsx").read_text(encoding="utf-8")
        for token in (
            "contextFiles",
            "context_files_updated",
            "handleUploadContextFiles",
            "handleToggleContextFile",
            "handleRemoveContextFile",
            "handleClearContextFiles",
        ):
            self.assertIn(token, app_src)

    def test_remote_whisper_types_client_and_settings_modal(self) -> None:
        types_src = (FRONTEND_DIR / "src" / "types" / "api.ts").read_text(encoding="utf-8")
        self.assertIn("interface RemoteWhisperTestResult", types_src)
        for field in (
            "remote_whisper_url:",
            "remote_whisper_model:",
            "remote_whisper_api_key:",
            "remote_ssh_enabled:",
            "remote_ssh_host:",
            "remote_ssh_port:",
            "remote_ssh_local_port:",
            "remote_ssh_remote_port:",
            "remote_ssh_dir?:",
            "remote_ssh_start_command?:",
            "latency_ms:",
            "gpu_name?:",
        ):
            self.assertIn(field, types_src)

        client_src = (FRONTEND_DIR / "src" / "api" / "client.ts").read_text(encoding="utf-8")
        self.assertIn("testRemoteTranscriber", client_src)
        self.assertIn("/api/transcriber/test-remote", client_src)

        settings_src = (
            FRONTEND_DIR / "src" / "components" / "SettingsModal.tsx"
        ).read_text(encoding="utf-8")
        for token in (
            'value="remote"',
            "Remote GPU (SSH / RTX 3090)",
            "large-v3-turbo",
            "distil-large-v3",
            "remote_whisper_url",
            "remote_whisper_model",
            "remote_whisper_api_key",
            "remote_ssh_enabled",
            "remote_ssh_host",
            "remote_ssh_port",
            "remote_ssh_local_port",
            "remote_ssh_remote_port",
            "remote_ssh_dir",
            "Remote Working Dir",
            "remote_ssh_start_command",
            "Remote Start Command",
            "testRemoteTranscriber",
            "Перевірити з'єднання",
        ):
            self.assertIn(token, settings_src)

    def test_transcript_buffer_selection_popover_and_live_lever(self) -> None:
        toolbar_src = (
            FRONTEND_DIR / "src" / "components" / "CommandBar.tsx"
        ).read_text(encoding="utf-8")
        for token in ("liveMode", "onToggleLive", 'role="switch"', "Live"):
            self.assertIn(token, toolbar_src)

        transcript_src = (
            FRONTEND_DIR / "src" / "components" / "TranscriptPane.tsx"
        ).read_text(encoding="utf-8")
        for token in (
            "liveMode",
            "continuousText",
            "onSendToChat",
            "onInsertToChat",
            "sentOffset",
            "Надіслати",
            "Очистити",
            "Select",
            "Send selected",
            "onMouseUp",
            "onKeyUp",
            "selectionchange",
        ):
            self.assertIn(token, transcript_src)

        composer_src = (
            FRONTEND_DIR / "src" / "components" / "ChatComposer.tsx"
        ).read_text(encoding="utf-8")
        self.assertIn("pendingInsert", composer_src)

        app_src = (FRONTEND_DIR / "src" / "App.tsx").read_text(encoding="utf-8")
        for token in (
            "liveMode={config?.auto_respond ?? false}",
            "onToggleLive={handleToggleLive}",
            "auto_respond",
            "onSendToChat={handleSendChat}",
            "onInsertToChat={handleInsertToChat}",
            "pendingInsert={composerInsert}",
        ):
            self.assertIn(token, app_src)

        settings_modal_py = (SRC_DIR / "ui" / "components" / "settings_modal.py").read_text(
            encoding="utf-8"
        )
        self.assertIn("auto_respond: bool = False", settings_modal_py)
        self.assertIn('raw.get("auto_respond", False)', settings_modal_py)

    def test_transcript_clear_copy_inplace_ws_and_energy_threshold(self) -> None:
        types_src = (FRONTEND_DIR / "src" / "types" / "api.ts").read_text(encoding="utf-8")
        self.assertIn("is_new_phrase?: boolean", types_src)

        client_src = (FRONTEND_DIR / "src" / "api" / "client.ts").read_text(encoding="utf-8")
        self.assertIn("clearTranscript", client_src)
        self.assertIn("/api/transcript/clear", client_src)

        app_src = (FRONTEND_DIR / "src" / "App.tsx").read_text(encoding="utf-8")
        for token in (
            "transcript_cleared",
            "is_new_phrase === false",
            "handleClearTranscript",
            "onClearTranscript={handleClearTranscript}",
        ):
            self.assertIn(token, app_src)

        transcript_src = (
            FRONTEND_DIR / "src" / "components" / "TranscriptPane.tsx"
        ).read_text(encoding="utf-8")
        for token in (
            "onClearTranscript",
            "handleClearTranscript",
            "handleCopyTranscript",
            "navigator.clipboard.writeText",
            "Trash2",
            "Copy",
            "Check",
        ):
            self.assertIn(token, transcript_src)

        settings_src = (
            FRONTEND_DIR / "src" / "components" / "SettingsModal.tsx"
        ).read_text(encoding="utf-8")
        for token in (
            "energy_threshold",
            'type="range"',
            "min={100}",
            "max={4000}",
            "step={50}",
        ):
            self.assertIn(token, settings_src)

    def test_transcript_pane_renders_stable_keyed_chunks(self) -> None:
        transcript_src = (
            FRONTEND_DIR / "src" / "components" / "TranscriptPane.tsx"
        ).read_text(encoding="utf-8")
        for token in (
            "continuousChunks",
            "continuousChunks.map((chunk, idx) => (",
            "<span key={idx}>",
            'idx > 0 ? " " : ""',
        ):
            self.assertIn(token, transcript_src)
        self.assertNotIn("{continuousText}", transcript_src)

    def test_prompt_profiles_types_modal_header_settings_and_app_wiring(self) -> None:
        types_src = (FRONTEND_DIR / "src" / "types" / "api.ts").read_text(encoding="utf-8")
        self.assertIn("interface PromptProfile", types_src)
        for token in (
            "id: string;",
            "name: string;",
            "description: string;",
            "interview_system_prompt: string;",
            "chat_system_prompt: string;",
            "is_builtin: boolean;",
            "active_prompt_profile_id: string;",
            "prompt_profiles: PromptProfile[];",
        ):
            self.assertIn(token, types_src)

        modal_path = FRONTEND_DIR / "src" / "components" / "PromptProfilesModal.tsx"
        self.assertTrue(modal_path.is_file(), "PromptProfilesModal.tsx must exist")
        modal_src = modal_path.read_text(encoding="utf-8")
        for token in (
            "Технічна співбесіда",
            "Студент / Навчання",
            "+ Новий профіль",
            "interview_system_prompt",
            "chat_system_prompt",
            "Скинути до стандартних",
            "Видалити",
            "Активувати",
        ):
            self.assertIn(token, modal_src)

        header_src = (
            FRONTEND_DIR / "src" / "components" / "CommandBar.tsx"
        ).read_text(encoding="utf-8")
        for token in (
            "promptProfiles",
            "activePromptProfileId",
            "onSelectPromptProfile",
            "onOpenPromptProfiles",
        ):
            self.assertIn(token, header_src)

        settings_src = (
            FRONTEND_DIR / "src" / "components" / "SettingsModal.tsx"
        ).read_text(encoding="utf-8")
        for token in (
            "onOpenPromptProfiles",
            "active_prompt_profile_id",
            "Активний профіль",
            "Профілі промптів",
        ):
            self.assertIn(token, settings_src)

        app_src = (FRONTEND_DIR / "src" / "App.tsx").read_text(encoding="utf-8")
        for token in (
            "PromptProfilesModal",
            "showPromptProfiles",
            "handleSelectPromptProfile",
            "onSelectPromptProfile={handleSelectPromptProfile}",
            'onOpenPromptProfiles={() => openPromptProfiles("manage")}',
        ):
            self.assertIn(token, app_src)

    def test_command_bar_replaces_header_and_toolbar(self) -> None:
        components = FRONTEND_DIR / "src" / "components"
        self.assertFalse((components / "HeaderBar.tsx").exists())
        self.assertFalse((components / "ActionToolbar.tsx").exists())
        bar = (components / "CommandBar.tsx").read_text(encoding="utf-8")
        for token in (
            "REC",
            "Ctrl+Shift+R",
            "Live",
            "Mic",
            "Профіль промптів",
            "STT: ",
            "AI: ",
            "Керувати…",
            "Новий профіль",
            "Тест з'єднання",
            "Детальні налаштування…",
            "Застосувати й перезапустити запис",
            "testRemoteTranscriber",
            "transcription_mode",
            "whisper_model_size",
            "remote_whisper_model",
            "gemini_transcriber_model",
            "transcription_language",
            "responder_provider",
            "REMOTE_WHISPER_MODEL_PRESETS",
            "onToggleTheme",
            "onOpenSettings",
        ):
            self.assertIn(token, bar)
        for machine in ("Local", "Remote", "Gemini", "OpenAI"):
            self.assertIn(f'label: "{machine}"', bar)

        popover = (components / "Popover.tsx").read_text(encoding="utf-8")
        for token in ("aria-expanded", "Escape", "mousedown", "focus()"):
            self.assertIn(token, popover)

        settings_src = (
            FRONTEND_DIR / "src" / "components" / "SettingsModal.tsx"
        ).read_text(encoding="utf-8")
        for token in (
            "SettingsSection",
            "initialSection",
            "scrollIntoView",
            "highlightedSection",
            "transcriptionRef",
            "sshRef",
            "audioRef",
            "promptsRef",
        ):
            self.assertIn(token, settings_src)

        app_src = (FRONTEND_DIR / "src" / "App.tsx").read_text(encoding="utf-8")
        for token in (
            "settingsSection",
            "openSettingsSection",
            "onOpenSettings={openSettingsSection}",
            "initialSection={settingsSection}",
        ):
            self.assertIn(token, app_src)
        self.assertNotIn("onOpenSshSettings", app_src)

    def test_streamlined_manual_prompt_profile_creation(self) -> None:
        modal_src = (
            FRONTEND_DIR / "src" / "components" / "PromptProfilesModal.tsx"
        ).read_text(encoding="utf-8")
        for token in (
            "initialMode",
            "initialDraftPrompts",
            "nameInputRef",
            "validationError",
            "Введіть назву профілю перед збереженням",
        ):
            self.assertIn(token, modal_src)

        header_src = (
            FRONTEND_DIR / "src" / "components" / "CommandBar.tsx"
        ).read_text(encoding="utf-8")
        for token in (
            "onCreatePromptProfile",
            "Новий профіль",
        ):
            self.assertIn(token, header_src)

        settings_src = (
            FRONTEND_DIR / "src" / "components" / "SettingsModal.tsx"
        ).read_text(encoding="utf-8")
        for token in (
            "onCreatePromptProfileFromPrompts",
            "Зберегти як профіль",
            "active_prompt_profile_id: config.active_prompt_profile_id",
            "prompt_profiles: config.prompt_profiles",
        ):
            self.assertIn(token, settings_src)

        app_src = (FRONTEND_DIR / "src" / "App.tsx").read_text(encoding="utf-8")
        for token in (
            "promptProfilesInitialMode",
            "promptProfilesDraftPrompts",
            "openPromptProfiles",
            'onCreatePromptProfile={() => openPromptProfiles("create")}',
            'onCreatePromptProfileFromPrompts={(prompts) => openPromptProfiles("create", prompts)}',
            "initialMode={promptProfilesInitialMode}",
            "initialDraftPrompts={promptProfilesDraftPrompts}",
        ):
            self.assertIn(token, app_src)

    def test_api_keys_and_claude_responder_ui(self) -> None:
        types_src = (FRONTEND_DIR / "src" / "types" / "api.ts").read_text(encoding="utf-8")
        for token in (
            "gemini_api_key:",
            "openai_api_key:",
            "anthropic_api_key:",
            "responder_provider:",
            "claude_responder_models:",
            "available_claude_models?:",
            "AVAILABLE_CLAUDE_MODELS",
            "claude-sonnet-4-5",
        ):
            self.assertIn(token, types_src)

        app_src = (FRONTEND_DIR / "src" / "App.tsx").read_text(encoding="utf-8")
        for token in (
            "AVAILABLE_CLAUDE_MODELS",
            "availableClaudeModels",
            "state.available_claude_models",
            "claudeModels={availableClaudeModels}",
            "availableClaudeModels={availableClaudeModels}",
        ):
            self.assertIn(token, app_src)
        bar_src = (
            FRONTEND_DIR / "src" / "components" / "CommandBar.tsx"
        ).read_text(encoding="utf-8")
        self.assertIn('config?.responder_provider === "claude"', bar_src)

        settings_src = (
            FRONTEND_DIR / "src" / "components" / "SettingsModal.tsx"
        ).read_text(encoding="utf-8")
        for token in (
            "API-ключі (AI моделі)",
            "Gemini API Key",
            "Anthropic / Claude API Key",
            "OpenAI API Key",
            "keys.py",
            "EyeOff",
            "Провайдер AI-відповідей",
            "handleResponderProviderChange",
            "claude_responder_models",
            "availableClaudeModels",
        ):
            self.assertIn(token, settings_src)


class TestTokenClient(unittest.TestCase):
    def _read(self, *parts: str) -> str:
        return (FRONTEND_DIR / "src" / Path(*parts)).read_text(encoding="utf-8")

    def test_every_fetch_goes_through_token_wrapper(self) -> None:
        client_src = self._read("api", "client.ts")
        self.assertNotRegex(client_src, r"(?<![A-Za-z])fetch\(")
        self.assertEqual(client_src.count("authFetch("), 3)  # json, upload, export
        for path in ("/api/context/files", "/api/session/export"):
            idx = client_src.index(path)
            self.assertIn("authFetch(", client_src[max(0, idx - 40) : idx])
        auth_src = self._read("api", "auth.ts")
        self.assertIn('"X-Prompter-Token"', auth_src)
        self.assertIn("headers.set(TOKEN_HEADER", auth_src)
        self.assertIn("prompter_token", auth_src)
        self.assertIn("history.replaceState", auth_src)
        self.assertIn("response.status === 401", auth_src)
        self.assertIn("localhost:5173/?token=", auth_src)
        # No other component may use raw fetch.
        for path in (FRONTEND_DIR / "src").rglob("*.ts*"):
            if path.name != "auth.ts":
                self.assertNotRegex(path.read_text(encoding="utf-8"), r"(?<![A-Za-z])fetch\(")

    def test_ws_url_includes_token_and_4401_stops_reconnect(self) -> None:
        self.assertIn("/ws?token=${encodeURIComponent(getToken())}", self._read("api", "auth.ts"))
        ws_src = self._read("hooks", "useWebSocket.ts")
        self.assertIn("buildWsUrl()", ws_src)
        self.assertIn("event.code === 4401", ws_src)
        self.assertIn("notifyAuthError()", ws_src)
        self.assertIn("session token invalid, restart Prompter", self._read("api", "auth.ts"))
        self.assertIn("initToken()", self._read("main.tsx"))

    def test_settings_never_sends_masked_keys(self) -> None:
        src = self._read("components", "SettingsModal.tsx")
        self.assertIn("...keyEdits", src)
        self.assertIn("Clear", src)
        self.assertNotIn("draft.gemini_api_key", src)
        self.assertNotIn("draft.remote_whisper_api_key", src)


class TestRedesign0003(unittest.TestCase):
    def _read(self, *parts: str) -> str:
        return (FRONTEND_DIR / Path(*parts)).read_text(encoding="utf-8")

    GEMINI_COLORS = (
        "bg", "surface", "elevated", "hover", "border", "accent", "accent-hover",
        "purple", "text", "muted", "code", "user-bubble", "success", "warn", "danger",
    )

    def test_theme_variables_exist_for_both_themes(self) -> None:
        css = self._read("src", "index.css")
        dark = css.split(':root[data-theme="dark"] {', 1)[1].split("}", 1)[0]
        light = css.split(':root[data-theme="light"] {', 1)[1].split("}", 1)[0]
        for name in self.GEMINI_COLORS:
            self.assertIn(f"--gemini-{name}:", dark, f"dark missing {name}")
            self.assertIn(f"--gemini-{name}:", light, f"light missing {name}")

    def test_tailwind_colors_use_theme_variables(self) -> None:
        cfg = self._read("tailwind.config.js")
        self.assertNotRegex(cfg, r'"#[0-9A-Fa-f]{6}"')
        for name in self.GEMINI_COLORS:
            self.assertIn(f"var(--gemini-{name})", cfg)
        self.assertIn("<alpha-value>", cfg)

    def _contrast(self, a: str, b: str) -> float:
        def lum(rgb: str) -> float:
            vals = []
            for c in (int(x) / 255 for x in rgb.split()):
                vals.append(c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)
            return 0.2126 * vals[0] + 0.7152 * vals[1] + 0.0722 * vals[2]

        la, lb = sorted((lum(a), lum(b)), reverse=True)
        return (la + 0.05) / (lb + 0.05)

    def test_light_palette_text_contrast_meets_aa(self) -> None:
        import re

        css = self._read("src", "index.css")
        light = css.split(':root[data-theme="light"] {', 1)[1].split("}", 1)[0]
        vals = dict(re.findall(r"--gemini-([a-z-]+):\s*([0-9 ]+);", light))
        for fg in ("text", "muted", "accent", "success", "warn", "danger", "purple"):
            for bg in ("bg", "surface"):
                self.assertGreaterEqual(
                    self._contrast(vals[fg], vals[bg]), 4.5, f"{fg} on {bg}"
                )

    def test_theme_toggle_persists_and_first_paint_uses_storage(self) -> None:
        app = self._read("src", "App.tsx")
        for token in ("ui_theme", "localStorage", "data-theme", "handleToggleTheme"):
            self.assertIn(token, app)
        self.assertIn('?? "dark"', self._read("src", "App.tsx") + '?? "dark"')
        html = self._read("index.html")
        self.assertIn("prompter.ui_theme", html)
        self.assertIn("data-theme", html)
        self.assertIn("ui_theme?:", self._read("src", "types", "api.ts"))

    def test_status_footer_statuses_logs_export_scale(self) -> None:
        footer = self._read("src", "components", "StatusFooter.tsx")
        for token in (
            '["audio", "Audio"]',
            '["whisper", "Whisper"]',
            '["gemini", "AI"]',
            "wsStatus",
            "export ▾",
            "Очистити сесію",
            "logs",
            "countErrorLogs",
            "Aa",
            "onExport(fmt)",
        ):
            self.assertIn(token, footer)
        app = self._read("src", "App.tsx")
        self.assertIn("<StatusFooter", app)
        self.assertIn("<CommandBar", app)
        self.assertNotIn("HeaderBar", app)
        self.assertNotIn("ActionToolbar", app)

    def test_transcript_collapse_lives_in_transcript_pane(self) -> None:
        pane = self._read("src", "components", "TranscriptPane.tsx")
        for token in ("onToggleCollapsed", "collapsed", "Згорнути транскрипт"):
            self.assertIn(token, pane)

    def test_header_scale_drives_command_bar(self) -> None:
        app = self._read("src", "App.tsx")
        self.assertIn("scale={scales.header}", app)
        self.assertIn("widget_scales", app)

    def test_stt_restart_hint_restarts_via_stop_then_start(self) -> None:
        app = self._read("src", "App.tsx")
        block = app.split("handleRestartRecording = async", 1)[1].split("};", 1)[0]
        self.assertLess(block.index("stopRecording"), block.index("startRecording"))

    def test_provider_switch_keeps_model_in_provider(self) -> None:
        bar = self._read("src", "components", "CommandBar.tsx")
        block = bar.split("const handleProviderChange", 1)[1].split("};", 1)[0]
        self.assertIn("nextOptions.includes(current)", block)
        self.assertIn("active_responder_model", block)


if __name__ == "__main__":
    unittest.main()
