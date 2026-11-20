"""Unit tests for main.py React/pywebview/legacy-tk CLI dispatch and frontend build artifacts."""

from __future__ import annotations

from pathlib import Path
import sys
import types
import unittest
from unittest.mock import MagicMock, patch

import main as entrypoint

REPO_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIR = REPO_ROOT / "frontend"


class MainCliAndLaunchTests(unittest.TestCase):
    def test_should_use_legacy_tk(self) -> None:
        self.assertFalse(entrypoint.should_use_legacy_tk(["main.py"]))
        self.assertTrue(entrypoint.should_use_legacy_tk(["main.py", "--legacy-tk"]))

    def test_resolve_server_port(self) -> None:
        self.assertIsNone(entrypoint.resolve_server_port(["main.py"]))
        self.assertEqual(entrypoint.resolve_server_port(["main.py", "--port", "9123"]), 9123)
        self.assertEqual(entrypoint.resolve_server_port(["main.py", "--port=9456"]), 9456)
        self.assertEqual(
            entrypoint.resolve_server_port(["main.py", "--port", "bad"], default=8765),
            8765,
        )

    def test_main_dispatches_to_webview_by_default(self) -> None:
        with (
            patch.object(entrypoint, "launch_webview_app") as mock_webview,
            patch.object(entrypoint, "launch_legacy_tk") as mock_tk,
        ):
            entrypoint.main(["main.py", "--port", "9001"])

        mock_webview.assert_called_once()
        self.assertEqual(mock_webview.call_args.kwargs.get("port"), 9001)
        mock_tk.assert_not_called()

    def test_main_dispatches_to_legacy_tk_when_flagged(self) -> None:
        with (
            patch.object(entrypoint, "launch_webview_app") as mock_webview,
            patch.object(entrypoint, "launch_legacy_tk") as mock_tk,
        ):
            entrypoint.main(["main.py", "--legacy-tk"])

        mock_tk.assert_called_once()
        mock_webview.assert_not_called()

    def test_launch_webview_app_starts_uvicorn_and_pywebview(self) -> None:
        fake_server = MagicMock()
        fake_server.started = True
        fake_server.should_exit = False

        fake_uvicorn = types.ModuleType("uvicorn")
        fake_uvicorn.Config = MagicMock(return_value="uv_cfg")
        fake_uvicorn.Server = MagicMock(return_value=fake_server)

        fake_webview = types.ModuleType("webview")
        fake_webview.create_window = MagicMock()
        fake_webview.start = MagicMock()

        fake_backend_server_app = types.ModuleType("backend.server.app")
        fake_backend_server_app.create_app = MagicMock(return_value="fastapi_app")

        cfg, cfg_path = entrypoint.build_startup_config(["main.py"])

        with patch.dict(
            sys.modules,
            {
                "uvicorn": fake_uvicorn,
                "webview": fake_webview,
                "backend.server.app": fake_backend_server_app,
            },
        ):
            entrypoint.launch_webview_app(cfg, cfg_path, host="127.0.0.1", port=8899)

        fake_backend_server_app.create_app.assert_called_once_with(config=cfg, config_path=cfg_path)
        fake_uvicorn.Config.assert_called_once()
        fake_webview.create_window.assert_called_once()
        self.assertEqual(fake_webview.create_window.call_args.args[1], "http://127.0.0.1:8899")
        fake_webview.start.assert_called_once()
        self.assertTrue(fake_server.should_exit)


class FrontendBuildTests(unittest.TestCase):
    def test_frontend_scaffold_and_dist_present(self) -> None:
        self.assertTrue((FRONTEND_DIR / "package.json").is_file())
        self.assertTrue((FRONTEND_DIR / "vite.config.ts").is_file())
        self.assertTrue((FRONTEND_DIR / "tailwind.config.js").is_file())

        expected_components = [
            "src/App.tsx",
            "src/api/client.ts",
            "src/hooks/useWebSocket.ts",
            "src/components/MarkdownRenderer.tsx",
            "src/components/SplitPane.tsx",
            "src/components/HeaderBar.tsx",
            "src/components/ActionToolbar.tsx",
            "src/components/TranscriptPane.tsx",
            "src/components/ChatPane.tsx",
            "src/components/ChatComposer.tsx",
            "src/components/ScalePopover.tsx",
            "src/components/SettingsModal.tsx",
            "src/components/LogDrawer.tsx",
        ]
        for rel in expected_components:
            self.assertTrue((FRONTEND_DIR / rel).is_file(), f"Missing frontend file: {rel}")

        dist_index = FRONTEND_DIR / "dist" / "index.html"
        self.assertTrue(dist_index.is_file(), "frontend/dist/index.html missing; run npm run build")
        html = dist_index.read_text(encoding="utf-8")
        self.assertIn("<div id=\"root\"></div>", html)
        self.assertIn("/assets/", html)


if __name__ == "__main__":
    unittest.main()
