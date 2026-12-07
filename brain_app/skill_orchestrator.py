"""Deterministic skill workflow planning shared by chat and AI Collaborator.

This module never calls a model. It uses bounded keyword/rule matching over the
latest task and the discovered skill metadata to compose a small workflow.
"""
from __future__ import annotations

import re


MAX_SELECTED_SKILLS = 8
MAX_ROLE_SKILLS = 4

# Each signal contributes skills in execution order. Rules are deliberately
# inspectable and testable: no model-based classifier is hidden in this router.
_SIGNAL_RULES = (
    (
        "security",
        re.compile(
            r"\b(security|secure|vulnerability|vulnerabilities|auth|authorization|"
            r"authentication|permission|secret|credential|ssrf|injection|csrf|"
            r"keamanan|keamanan|celah|kerentanan|otorisasi|autentikasi|rahasia)\b",
            re.I,
        ),
        ("security-audit", "code-review"),
    ),
    (
        "debugging",
        re.compile(
            r"\b(debug|debugging|bug|error|exception|traceback|crash|broken|"
            r"regression|failing|failed|failure|fix|repair|troubleshoot|"
            r"perbaiki|memperbaiki|error|gagal|rusak|macet|tidak jalan|"
            r"tidak bekerja|masalah|bermasalah)\b",
            re.I,
        ),
        ("systematic-debugging", "test-driven-development", "code-review"),
    ),
    (
        "review",
        re.compile(
            r"\b(review|reviewer|audit code|inspect the diff|pull request review|"
            r"code review|cek kode|bedah kode|audit kode|tinjau kode)\b",
            re.I,
        ),
        ("code-review",),
    ),
    (
        "refactoring",
        re.compile(
            r"\b(refactor|refactoring|restructure|simplify|cleanup|clean up|"
            r"rapikan|refaktor|restrukturisasi|sederhanakan)\b",
            re.I,
        ),
        ("safe-refactoring", "test-driven-development", "code-review"),
    ),
    (
        "architecture",
        re.compile(
            r"\b(architecture|architectural|system design|design system|"
            r"migration|migrate|scalability|trade.?off|arsitektur|rancang bangun|"
            r"migrasi|desain sistem)\b",
            re.I,
        ),
        ("architecture-review", "engineering-plan"),
    ),
    (
        "performance",
        re.compile(
            r"\b(performance|profil(e|ing)|optimi[sz]e|latency|throughput|"
            r"memory leak|slow|bottleneck|performa|optimasi|lambat|boros memori)\b",
            re.I,
        ),
        ("performance-profiling", "systematic-debugging"),
    ),
    (
        "frontend",
        re.compile(
            r"\b(front.?end|frontend|web ?ui|web app|react|playcanvas|vite|"
            r"component|css|layout|responsive|accessibility|aksesibilitas|"
            r"antarmuka|tampilan|halaman web|ui)\b",
            re.I,
        ),
        ("web-app-qa", "javascript-typescript", "test-driven-development"),
    ),
    (
        "research",
        re.compile(
            r"\b(research|documentation|docs|official docs|api reference|"
            r"latest|up.?to.?date|web search|cek web|baca dokumentasi|"
            r"riset|dokumentasi|terbaru|referensi api)\b",
            re.I,
        ),
        ("sifo-web-research", "sifo-native-intelligence"),
    ),
    (
        "git",
        re.compile(
            r"\b(git|branch|commit|push|pull request|pull-request|merge|"
            r"repository|repo|github|gitlab|branch|commit|push|merge)\b",
            re.I,
        ),
        ("git-pr-workflow", "code-review"),
    ),
    (
        "skill-orchestration",
        re.compile(
            r"\b(orchestrat|workflow|workflows|multi.?agent|subagent|"
            r"cooperat|collaborat|bekerja sama|bekerjasama|kolaborasi|"
            r"otomatis|automatic|automatically|deterministic|dag|pipeline|"
            r"skill manager|mesin skill)\b",
            re.I,
        ),
        ("engineering-plan", "architecture-review", "skill-authoring", "code-review"),
    ),
    (
        "skill-authoring",
        re.compile(
            r"\b(skill|skills|agent skill|skill.md|skill pack|skill manager|"
            r"opencode skill|codex skill|hermes skill|buat skill|kelola skill)\b",
            re.I,
        ),
        ("skill-authoring", "engineering-plan", "code-review"),
    ),
    (
        "implementation",
        re.compile(
            r"\b(implement|implementation|build|create|add|develop|write code|"
            r"program|programming|coding|feature|integrate|buat|tambahkan|"
            r"tambah|kembangkan|implementasikan|integrasikan|fitur|bangun)\b",
            re.I,
        ),
        ("engineering-plan", "test-driven-development", "code-review"),
    ),
)

_LANGUAGE_RULES = (
    (re.compile(r"\b(python|django|fastapi|flask|pytest)\b", re.I), "python-professional"),
    (re.compile(r"\b(javascript|typescript|react|node(?:\.js)?|vite|playcanvas)\b", re.I), "javascript-typescript"),
    (re.compile(r"\b(rust|cargo)\b", re.I), "rust-programming"),
    (re.compile(r"\b(c\+\+|cpp|cmake)\b", re.I), "cpp-programming"),
    (re.compile(r"\b(\bc\b|clang|gcc)\b", re.I), "c-programming"),
    (re.compile(r"\b(go|golang|gopls)\b", re.I), "go-programming"),
    (re.compile(r"\b(java|jvm|maven|gradle)\b", re.I), "java-programming"),
    (re.compile(r"\b(csharp|c#|dotnet|\.net)\b", re.I), "csharp-dotnet"),
    (re.compile(r"\b(php|laravel|composer)\b", re.I), "php-programming"),
    (re.compile(r"\b(bash|shell script|shell scripting|systemd|linux)\b", re.I), "bash-shell-scripting"),
    (re.compile(r"\b(sql|sqlite|database|postgres(?:ql)?|mysql)\b", re.I), "sql-databases"),
)

_REPO_CONTEXT = re.compile(
    r"\b(sifo|sifo-super-chat|brain_app|core_project|install\.sh|uninstaller\.sh|"
    r"opencode_skills|lsp_native|web ui|webui|installer|uninstaller)\b",
    re.I,
)


def _available_record_map(skill_records):
    result = {}
    for item in skill_records or ():
        if not isinstance(item, dict):
            continue
        skill_id = item.get("id")
        if isinstance(skill_id, str) and skill_id:
            result[skill_id] = item
    return result


def plan_skill_workflow(task, skill_records, explicit_skill_ids=None):
    """Return a deterministic, permission-aware skill plan for one latest task."""
    text = str(task or "").strip()[:12_000]
    explicit = {
        str(item).strip()
        for item in (explicit_skill_ids or ())
        if isinstance(item, str) and item.strip()
    }
    available = _available_record_map(skill_records)
    selected = []
    reasons = {}
    signals = []

    def add(skill_id, reason, *, explicit_request=False):
        record = available.get(skill_id)
        if record is None:
            return
        if record.get("permission") == "deny":
            return
        if record.get("requires_approval") and not explicit_request:
            return
        if not explicit_request and not record.get("visible_to_agent", True):
            return
        if skill_id not in selected:
            if len(selected) >= MAX_SELECTED_SKILLS:
                return
            selected.append(skill_id)
            reasons[skill_id] = reason

    # Explicit @skill-id requests are honored first, subject to the existing
    # OpenCode allow/ask/deny policy. A denied skill is never force-loaded.
    for skill_id in sorted(explicit):
        add(skill_id, "explicitly requested by the user", explicit_request=True)

    for signal, pattern, skill_ids in _SIGNAL_RULES:
        if pattern.search(text):
            signals.append(signal)
            for skill_id in skill_ids:
                add(skill_id, f"matched the {signal} task signal")

    # The current SIFO project contract is only injected for tasks that mention
    # SIFO, the repository, or its implementation/deployment surfaces.
    if _REPO_CONTEXT.search(text):
        add("sifo-super-chat-project", "SIFO repository/project context detected")
        if any(signal in signals for signal in ("debugging", "implementation", "research")):
            add("sifo-native-intelligence", "SIFO source-code and research tools are relevant")

    # Language-specific guidance is added only when the task names a language
    # or framework. It is not inferred from installed toolchains.
    for pattern, skill_id in _LANGUAGE_RULES:
        if pattern.search(text):
            add(skill_id, "language or framework explicitly detected")
            break

    # Custom Codex/Hermes skills can participate without hard-coded IDs.
    # Their declared triggers and tags are matched locally against the latest task.
    task_folded = text.casefold()
    for record in sorted(available.values(), key=lambda item: str(item.get("id", ""))):
        skill_id = str(record.get("id", ""))
        if record.get("permission") == "deny" or not record.get("visible_to_agent", True):
            continue
        terms = list(record.get("triggers") or []) + list(record.get("tags") or [])
        domain = record.get("domain")
        if isinstance(domain, str) and domain:
            terms.append(domain)
        matched = [
            str(term).strip()
            for term in terms
            if isinstance(term, str) and len(term.strip()) >= 3
            and term.strip().casefold() in task_folded
        ]
        if matched:
            add(skill_id, "matched declared skill metadata: " + ", ".join(matched[:3]))

    # Add LSP guidance for code-navigation/debugging tasks only if discoverable.
    if any(signal in signals for signal in ("debugging", "implementation", "review", "refactoring")):
        add("lsp-code-intelligence", "source navigation and diagnostics may help")

    return {
        "workflow": signals[0] if signals else ("explicit-skills" if selected else "general"),
        "signals": signals,
        "selected": selected,
        "reasons": reasons,
        "stages": ["inspect", "analyze", "act", "verify"] if selected else [],
        "selection_mode": "deterministic-rules",
        "requires_model_for_selection": False,
    }


_ROLE_SKILLS = (
    (re.compile(r"architect|planner|lead", re.I), ("engineering-plan", "architecture-review")),
    (re.compile(r"root.?cause|debug", re.I), ("systematic-debugging", "lsp-code-intelligence", "test-driven-development")),
    (re.compile(r"critic|red.?team|review", re.I), ("code-review", "security-audit")),
    (re.compile(r"evidence|research", re.I), ("sifo-web-research", "sifo-native-intelligence")),
    (re.compile(r"implementation|engineer", re.I), ("test-driven-development", "safe-refactoring")),
    (re.compile(r"security|risk", re.I), ("security-audit", "code-review")),
    (re.compile(r"performance|optimization", re.I), ("performance-profiling", "systematic-debugging")),
    (re.compile(r"quality|assurance|\bqa\b", re.I), ("web-app-qa", "test-driven-development", "code-review")),
)


def assign_skills_to_roles(role_names, selected_skill_ids):
    """Distribute already-selected skills to Collaborator roles without model calls."""
    selected = set(selected_skill_ids or ())
    assignments = {}
    for role in role_names or ():
        label = str(role or "Independent Specialist")
        role_skills = ()
        for pattern, candidates in _ROLE_SKILLS:
            if pattern.search(label):
                role_skills = candidates
                break
        assigned = [skill_id for skill_id in role_skills if skill_id in selected]
        if not assigned:
            assigned = [skill_id for skill_id in selected_skill_ids or ()][:1]
        assignments[label] = assigned[:MAX_ROLE_SKILLS]
    return assignments
