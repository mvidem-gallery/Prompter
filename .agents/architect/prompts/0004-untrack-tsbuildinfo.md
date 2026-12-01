# Prompt 0004: Untrack tsconfig.tsbuildinfo
Status: done
Branch: prompt/0004-untrack-tsbuildinfo
Opened: 2026-12-01

## Original prompt
Untrack src/frontend/tsconfig.tsbuildinfo (TypeScript build cache that changes on every build and blocks merges into the
dev checkout) and ignore it.

## Plan
1. frontend (trivial/medium): `git rm --cached src/frontend/tsconfig.tsbuildinfo`; add `*.tsbuildinfo` to
   `src/frontend/.gitignore`. The file stays on disk.

## Summary
Untracked src/frontend/tsconfig.tsbuildinfo and ignored *.tsbuildinfo (fe-0006); the frontend tests pass (104).
