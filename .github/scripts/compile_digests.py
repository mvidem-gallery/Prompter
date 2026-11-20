import glob
import json
import os
import subprocess
import sys
import yaml

ROLES = ("architect", "architect-ops", "backend", "frontend")


def load_yaml(path, default):
    if not os.path.exists(path):
        return default
    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return data if data is not None else default


def read_nonempty_lines(path):
    if not os.path.exists(path):
        return []
    with open(path, "r", encoding="utf-8") as f:
        lines = [ln.rstrip() for ln in f.readlines()]
    return [ln for ln in lines if ln.strip() and not ln.strip().startswith("# ")]


def list_md_basenames(directory, pattern="*.md"):
    if not os.path.isdir(directory):
        return []
    return sorted(os.path.basename(p) for p in glob.glob(os.path.join(directory, pattern)))


def detect_latest_codegen_sha(root):
    res = subprocess.run(
        [
            "git",
            "-C",
            root,
            "log",
            "-n",
            "1",
            "--author=codegen-bot@trio.local",
            "--format=%H",
            "--",
            ".agents/packages/api-client",
        ],
        capture_output=True,
        text=True,
    )
    if res.returncode == 0 and res.stdout.strip():
        return res.stdout.strip()
    return None


def read_exit_signals(root):
    lines = []
    for role in ("backend", "frontend", "architect-ops"):
        candidates = [
            os.path.join(root, ".worktrees", role, ".agents", role, "exit.json"),
            os.path.join(root, ".agents", role, "exit.json"),
        ]
        found = None
        for path in candidates:
            if os.path.isfile(path):
                found = path
                break
        if not found:
            lines.append(f"- `{role}`: _no exit.json_")
            continue
        try:
            with open(found, "r", encoding="utf-8") as f:
                data = json.load(f)
            status = data.get("status", "UNKNOWN")
            summary = data.get("summary", "").strip()
            task_id = data.get("task_id")
            prefix = f" (task `{task_id}`)" if task_id else ""
            lines.append(f"- `{role}`: **{status}**{prefix} — {summary or 'no summary'}")
        except (OSError, json.JSONDecodeError) as exc:
            lines.append(f"- `{role}`: **INVALID** ({exc})")
    return lines


def build_review_index(reviews_data):
    index = {}
    for entry in reviews_data.get("reviews", []) or []:
        cid = entry.get("change_id") or entry.get("id")
        if cid:
            index[cid] = entry
    return index


def classify_changes(changes_data, review_index):
    unreviewed, flagged = [], []
    for ch in changes_data.get("changes", []) or []:
        if ch.get("status") in ("reverted", "abandoned", "closed"):
            continue
        cid = ch.get("id")
        verdict = (review_index.get(cid) or {}).get("verdict")
        if not verdict:
            unreviewed.append(ch)
        elif verdict == "reviewed-flagged":
            flagged.append((ch, review_index[cid]))
    return unreviewed, flagged


def format_change_lines(items):
    if not items:
        return ["- None"]
    out = []
    for ch in items:
        cid = ch.get("id", "unknown")
        cls = ch.get("class", "unknown")
        ref = ch.get("branch") or ch.get("commit") or "n/a"
        summary = ch.get("summary", "")
        out.append(f"- `{cid}` [{cls}] (`{ref}`): {summary}")
    return out


def format_flagged_lines(items):
    if not items:
        return ["- None"]
    out = []
    for ch, rev in items:
        cid = ch.get("id", "unknown")
        note = rev.get("notes") or rev.get("reason") or "See `.agents/architect/reviews.yaml`"
        out.append(f"- `{cid}`: {note}")
    return out


def format_tasks_for_role(tasks, target_role):
    done_ids = {t.get("id") for t in tasks if t.get("status") == "done" and t.get("id")}
    role_tasks = [
        t for t in tasks
        if t.get("owner") == target_role and t.get("status") not in ("done", "abandoned")
    ]
    if not role_tasks:
        return ["- None"]

    lines = []
    for t in role_tasks:
        tid = t.get("id", "unknown")
        status = t.get("status", "ready")
        title = t.get("title", "")
        branch = t.get("branch")
        deps = [d for d in (t.get("depends_on") or []) if d not in done_ids]
        dep_note = f" [waiting on: {', '.join(deps)}]" if deps else ""
        br_note = f" (`{branch}`)" if branch else ""
        lines.append(f"- `{tid}` [{status}]{br_note}: {title}{dep_note}")
        for criterion in t.get("acceptance") or []:
            lines.append(f"  - Acceptance: {criterion}")
    return lines


def format_tasks_overview(tasks):
    done_ids = {t.get("id") for t in tasks if t.get("status") == "done" and t.get("id")}
    active = [t for t in tasks if t.get("status") not in ("done", "abandoned")]
    if not active:
        return ["- None"]
    lines = []
    for t in active:
        tid = t.get("id", "unknown")
        owner = t.get("owner", "unassigned")
        status = t.get("status", "ready")
        title = t.get("title", "")
        deps = [d for d in (t.get("depends_on") or []) if d not in done_ids]
        dep_note = f" (waiting on {', '.join(deps)})" if deps else ""
        lines.append(f"- `{tid}` (`{owner}`, **{status}**): {title}{dep_note}")
    return lines


def load_disputes_state(agents_dir):
    """Load structured disputes/responses/rulings with legacy markdown fallback."""
    fe_yaml = os.path.join(agents_dir, "frontend", "disputes.yaml")
    be_yaml = os.path.join(agents_dir, "backend", "disputes.yaml")
    ru_yaml = os.path.join(agents_dir, "architect", "rulings.yaml")

    if os.path.exists(fe_yaml) or os.path.exists(be_yaml) or os.path.exists(ru_yaml):
        fe_items = load_yaml(fe_yaml, {}).get("disputes", []) or []
        be_items = load_yaml(be_yaml, {}).get("responses", []) or []
        ru_items = load_yaml(ru_yaml, {}).get("rulings", []) or []

        be_by_id = {r.get("id"): r for r in be_items if r.get("id")}
        ru_by_id = {r.get("dispute_id") or r.get("id"): r for r in ru_items if (r.get("dispute_id") or r.get("id"))}

        open_disputes = [d for d in fe_items if d.get("status") not in ("resolved", "closed")]

        # Backend sees open disputes not yet responded to (or still disputed without ruling)
        be_pending = []
        for d in open_disputes:
            did = d.get("id", "unknown")
            resp = be_by_id.get(did)
            if not resp:
                be_pending.append(
                    f"- `{did}` ({d.get('surface', 'api')}): needs `{d.get('needed', '')}` "
                    f"(current: `{d.get('current', '')}`; impact: {d.get('impact', '')})"
                )

        # Frontend sees Backend responses to open disputes
        fe_responses = []
        for d in open_disputes:
            did = d.get("id", "unknown")
            resp = be_by_id.get(did)
            if resp:
                fe_responses.append(
                    f"- `{did}` [{resp.get('action', 'keep')}]: {resp.get('rationale', '')}"
                )

        # Architect sees open disputes needing ruling (especially where backend responded 'keep')
        arch_disputes = []
        for d in open_disputes:
            did = d.get("id", "unknown")
            resp = be_by_id.get(did)
            ruling = ru_by_id.get(did)
            if ruling and ruling.get("status") in ("executed", "closed"):
                continue
            resp_tag = f"backend={resp.get('action')}" if resp else "awaiting backend response"
            ruling_tag = f", ruling={ruling.get('outcome')}" if ruling else ""
            arch_disputes.append(
                f"- `{did}` ({d.get('surface', 'api')}, {resp_tag}{ruling_tag}): {d.get('needed', '')}"
            )

        active_rulings = [
            f"- `{r.get('dispute_id') or r.get('id')}` [**{r.get('outcome', 'ruling')}**]: {r.get('summary', '')}"
            for r in ru_items
            if r.get("status") not in ("executed", "closed")
        ]

        return (
            arch_disputes or ["- None"],
            be_pending or ["- None"],
            fe_responses or ["- None"],
            active_rulings or ["- None"],
        )

    # Legacy markdown fallback
    fe_md = read_nonempty_lines(os.path.join(agents_dir, "frontend", "disputes.md"))
    be_md = read_nonempty_lines(os.path.join(agents_dir, "backend", "disputes.md"))
    ru_md = read_nonempty_lines(os.path.join(agents_dir, "architect", "rulings.md"))
    return (
        fe_md or ["- None"],
        fe_md or ["- None"],
        be_md or ["- None"],
        ru_md or ["- None"],
    )


def extract_corrections_for(root, target_role):
    hits = []
    for src_role in ROLES:
        if src_role == target_role:
            continue
        yaml_path = os.path.join(root, ".agents", src_role, "corrections.yaml")
        if os.path.exists(yaml_path):
            entries = load_yaml(yaml_path, {}).get("corrections", []) or []
            for entry in entries:
                if entry.get("status") in ("fixed", "resolved", "closed"):
                    continue
                if entry.get("target_role") == target_role:
                    cid = entry.get("id", "corr")
                    tfile = entry.get("target_file", "")
                    issue = entry.get("issue", "")
                    truth = entry.get("truth", "")
                    hits.append(f"- `{cid}` from `{src_role}` on `{tfile}`: {issue} -> {truth}")
            continue

        # Legacy markdown fallback
        md_path = os.path.join(root, ".agents", src_role, "corrections.md")
        for line in read_nonempty_lines(md_path):
            low = line.lower()
            if target_role in low and "resolved" not in low and "fixed" not in low:
                hits.append(f"- From `{src_role}`: {line.lstrip('-* ')}")
    return hits or ["- None"]


def main():
    root = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.getcwd())
    agents_dir = os.path.join(root, ".agents")
    digests_dir = os.path.join(agents_dir, "digests")
    os.makedirs(digests_dir, exist_ok=True)

    reviews_data = load_yaml(os.path.join(agents_dir, "architect", "reviews.yaml"), {})
    approved_sha = reviews_data.get("approved_contract_sha") or "null"
    latest_codegen_sha = detect_latest_codegen_sha(root) or "null"
    review_index = build_review_index(reviews_data)

    tasks_data = load_yaml(os.path.join(agents_dir, "architect", "tasks.yaml"), {})
    tasks = tasks_data.get("tasks", []) or []

    be_changes = load_yaml(os.path.join(agents_dir, "backend", "changes.yaml"), {})
    fe_changes = load_yaml(os.path.join(agents_dir, "frontend", "changes.yaml"), {})

    be_unrev, be_flagged = classify_changes(be_changes, review_index)
    fe_unrev, fe_flagged = classify_changes(fe_changes, review_index)

    arch_disputes, be_pending_disputes, fe_dispute_responses, active_rulings = load_disputes_state(agents_dir)

    open_questions = list_md_basenames(os.path.join(agents_dir, "architect", "questions"), "QUESTION-*.md")
    draft_questions = [
        f"{r}/{f}"
        for r in ("backend", "frontend", "architect-ops")
        for f in list_md_basenames(os.path.join(agents_dir, r, "questions"), "draft-*.md")
    ]
    draft_proposals = [
        f"{r}/{f}"
        for r in ("backend", "frontend", "architect-ops")
        for f in list_md_basenames(os.path.join(agents_dir, r, "proposals"), "draft-*.md")
    ]

    contract_sync_note = ""
    if latest_codegen_sha != "null" and latest_codegen_sha != approved_sha:
        contract_sync_note = (
            f" _(new `codegen-bot` commit `{latest_codegen_sha}` ready to promote to `approved_contract_sha`)_"
        )

    # 1. Architect Startup Digest
    arch_lines = [
        "# Architect Startup Digest",
        f"- **approved_contract_sha:** `{approved_sha}`{contract_sync_note}",
        f"- **latest_codegen_sha:** `{latest_codegen_sha}`",
        f"- **Unreviewed Cap Status:** Backend `{len(be_unrev)}/3` | Frontend `{len(fe_unrev)}/3`",
        "",
        "## Last Sub-Run Exit Signals",
        *read_exit_signals(root),
        "",
        "## Active Dispatch Board (`.agents/architect/tasks.yaml`)",
        *format_tasks_overview(tasks),
        "",
        "## Review SLA Queue (Backend)",
        *format_change_lines(be_unrev),
        "",
        "## Review SLA Queue (Frontend)",
        *format_change_lines(fe_unrev),
        "",
        "## Draft Questions & Proposals to Promote",
        *([f"- Question draft: `.agents/{q}`" for q in draft_questions] or ["- No draft questions"]),
        *([f"- Proposal draft: `.agents/{p}`" for p in draft_proposals] or ["- No draft proposals"]),
        "",
        "## Open Human Questions",
        *([f"- `.agents/architect/questions/{q}`" for q in open_questions] or ["- None"]),
        "",
        "## Active Disputes Requiring Attention",
        *arch_disputes,
        "",
        "## Correction Requests Targeting Architect",
        *extract_corrections_for(root, "architect"),
        "",
    ]

    # 2. Backend Startup Digest
    be_lines = [
        "# Backend Startup Digest",
        f"- **approved_contract_sha:** `{approved_sha}`",
        f"- **latest_codegen_sha:** `{latest_codegen_sha}`",
        f"- **Unreviewed Changes:** `{len(be_unrev)}/3` (4th forces `AWAITING_REVIEW`)",
        "",
        "## Assigned Tasks",
        *format_tasks_for_role(tasks, "backend"),
        "",
        "## Flagged Changes (Fix Required)",
        *format_flagged_lines(be_flagged),
        "",
        "## Open Frontend Disputes (Respond Same Session)",
        *be_pending_disputes,
        "",
        "## Active Architect Rulings",
        *active_rulings,
        "",
        "## Correction Requests Targeting Backend",
        *extract_corrections_for(root, "backend"),
        "",
    ]

    # 3. Frontend Startup Digest
    fe_lines = [
        "# Frontend Startup Digest",
        f"- **approved_contract_sha:** `{approved_sha}` (sync `.agents/packages/api-client/` to this SHA)",
        f"- **latest_codegen_sha:** `{latest_codegen_sha}`",
        f"- **Unreviewed Changes:** `{len(fe_unrev)}/3` (4th forces `AWAITING_REVIEW`)",
        "",
        "## Assigned Tasks",
        *format_tasks_for_role(tasks, "frontend"),
        "",
        "## Flagged Changes (Fix Required)",
        *format_flagged_lines(fe_flagged),
        "",
        "## Backend Dispute Responses",
        *fe_dispute_responses,
        "",
        "## Active Architect Rulings",
        *active_rulings,
        "",
        "## Correction Requests Targeting Frontend",
        *extract_corrections_for(root, "frontend"),
        "",
    ]

    # 4. Architect-Ops Startup Digest
    ops_lines = [
        "# Architect-Ops Startup Digest",
        f"- **approved_contract_sha:** `{approved_sha}`",
        "",
        "## Assigned Tasks",
        *format_tasks_for_role(tasks, "architect-ops"),
        "",
        "## Active Architect Rulings",
        *active_rulings,
        "",
        "## Correction Requests Targeting Architect-Ops",
        *extract_corrections_for(root, "architect-ops"),
        "",
    ]

    outputs = {
        "architect-startup.md": arch_lines,
        "backend-startup.md": be_lines,
        "frontend-startup.md": fe_lines,
        "architect-ops-startup.md": ops_lines,
    }
    for fname, content in outputs.items():
        with open(os.path.join(digests_dir, fname), "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(content))


if __name__ == "__main__":
    main()
