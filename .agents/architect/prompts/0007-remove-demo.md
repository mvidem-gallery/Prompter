# Prompt 0007: Remove demo
Status: done
Branch: prompt/0007-remove-demo
Opened: 2026-12-01

## Original prompt
delete the demo part from the README and github

## Plan
architect-ops removes the "## 📖 Demo" section (heading, upstream video link, following `---`) from README.md.
The video is an upstream GitHub user-attachment, not a file in this repo; it disappears from the GitHub page once the
release is pushed. The human pushes (Trio has git.remote: none).

## Summary
Demo section (heading, upstream video link, rule) removed from README.md (ee6ace6).
