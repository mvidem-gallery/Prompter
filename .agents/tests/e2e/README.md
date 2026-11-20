# E2E Smoke Tests

Cross-boundary end-to-end smoke tests and fixtures for the redesigned Prompter pipeline:

`AppConfig -> EventBus -> mocked AudioTranscriber -> mocked GeminiResponder -> SessionStore / exporter -> PrompterApp`

## Running

```bash
python scripts/run_tests.py --suite e2e -v
```

Or directly via `unittest`:

```bash
python -m unittest discover -s .agents/tests/e2e -t . -p "test_*.py" -v
```
