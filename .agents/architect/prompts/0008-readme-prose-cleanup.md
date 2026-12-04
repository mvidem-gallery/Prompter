# Prompt 0008: README prose cleanup
Status: open
Branch: prompt/0008-readme-prose-cleanup
Opened: 2026-12-05

## Original prompt
/avoid-ai-writing: run it on every file with text (not code), that users will see on the github

## Plan
Only README.md is project-authored prose visible on GitHub. Excluded: LICENSE (legal text), requirements.txt and
.gitignore files (not prose), vendored pocketsphinx-data README/LICENSE.txt (upstream files).
architect-ops applies the avoid-ai-writing pass to README.md in edit mode, `docs` context: minimal edits to flagged
spans only; no new facts, first person, or em dashes; code blocks, commands, URLs, headings (except Title Case
fixes), and quoted UI labels untouched.

## Summary
