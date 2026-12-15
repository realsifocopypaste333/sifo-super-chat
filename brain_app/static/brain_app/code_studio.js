(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const state = { files: [], openFiles: [], current: null, sessionId: "", dirty: false, models: [], selected: [], debateId: "", pollTimer: null, bottom: "chat", chatHistory: [], chatTranscript: [], diagnostics: null, output: [], tasks: [], collapsedFolders: new Set(), validatedPatch: "", patchInfo: null, latestAgentText: "", autoPipelineRunning: false, autoRepairCycle: 0, deterministicPlan: null, deterministicPlanKind: "command", deterministicSpec: null, deterministicWizard: null };
  const csrf = () => document.cookie.split(";").map(x => x.trim()).find(x => x.startsWith("csrftoken="))?.slice(10) || "";
  const api = async (url, options = {}) => {
    const headers = { ...(options.body ? { "Content-Type": "application/json" } : {}), ...(options.method === "POST" ? { "X-CSRFToken": csrf() } : {}), ...(options.headers || {}) };
    const response = await fetch(url, { credentials: "same-origin", ...options, headers });
    let data = {};
    try { data = await response.json(); } catch {}
    if (!response.ok) throw new Error(data.error || data.detail || ("HTTP " + response.status));
    return data;
  };
  const toast = (message, error = false) => {
    const el = $("toast"); el.textContent = message; el.classList.toggle("error", error); el.classList.add("show");
    clearTimeout(toast.timer); toast.timer = setTimeout(() => el.classList.remove("show"), 3600);
  };
  const post = (url, payload) => api(url, { method: "POST", body: JSON.stringify(payload) });
  const log = (message, type = "info") => {
    state.output.unshift({ message, type, time: new Date().toLocaleTimeString() });
    state.output = state.output.slice(0, 80);
    if (state.bottom === "output") renderBottom();
  };
  const setSession = (id) => {
    state.sessionId = id || "";
    try { if (id) localStorage.setItem("sifo-code-session", id); else localStorage.removeItem("sifo-code-session"); } catch {}
    $("session-state").textContent = id ? "SESSION ACTIVE" : "NO SESSION";
    $("session-state").classList.toggle("active", !!id);
    $("start-session").disabled = !!id;
    $("finish-session").disabled = !id;
    $("save-file").disabled = !id || !state.current || !state.dirty;
    const deterministicExecute = $("deterministic-execute-button");
    if (deterministicExecute) deterministicExecute.disabled = !id || !state.deterministicPlan;
  };
  const startSession = async () => {
    if (state.sessionId) return state.sessionId;
    const goal = $("coding-goal").value.trim() || "Collaborative coding session for SIFO-Super-Chat";
    const result = await post("/api/code/session/start/", { goal });
    if (!result.session_id) throw new Error("Server did not return a valid coding session ID.");
    setSession(result.session_id);
    log("Coding session started. Related coding history loaded from SIFO memory.");
    if (result.related_context?.results?.length) {
      $("bottom-content").textContent = "Loaded " + result.related_context.results.length + " related coding-memory records from the existing SQLite stores.";
    }
    toast("Coding session started");
    return state.sessionId;
  };
  const finishSession = async () => {
    if (!state.sessionId) return;
    if (state.openFiles.some(file => file.dirty)) { toast("Save all dirty tabs before finishing the coding session.", true); return; }
    const result = await post("/api/code/session/finish/", { session_id: state.sessionId });
    const captured = result.auto_capture?.captured ?? 0;
    setSession("");
    toast("Session closed · " + captured + " Git changes captured");
    log("Session finished. Automatic Git workspace capture: " + captured + " files.");
    await refreshWorkspace();
  };
  const fileIcon = (path) => {
    const ext = path.split(".").pop().toLowerCase();
    return ({py:"",js:"",jsx:"",ts:"",tsx:"",html:"◇",css:"▣",json:"{}",md:"▤",yml:"⚙",yaml:"⚙",sh:"⌁",sql:"▤"})[ext] || "·";
  };
  const renderFiles = () => {
    const q = $("file-filter").value.trim().toLowerCase();
    const files = state.files.filter(path => !q || path.toLowerCase().includes(q));
    const tree = $("file-tree"); tree.replaceChildren();
    if (!files.length) { tree.innerHTML = '<div class="muted tree-empty">No matching source files.</div>'; return; }
    const root = { folders: new Map(), files: [] };
    files.forEach(path => {
      const parts = path.split("/");
      let node = root;
      parts.slice(0, -1).forEach(part => {
        if (!node.folders.has(part)) node.folders.set(part, { folders: new Map(), files: [] });
        node = node.folders.get(part);
      });
      node.files.push(path);
    });
    const renderNode = (node, depth, prefix) => {
      [...node.folders.keys()].sort((a, b) => a.localeCompare(b)).forEach(name => {
        const folderPath = prefix ? prefix + "/" + name : name;
        const collapsed = state.collapsedFolders.has(folderPath);
        const row = document.createElement("button"); row.type = "button";
        row.className = "folder-row"; row.style.paddingLeft = (6 + depth * 13) + "px";
        row.textContent = (collapsed ? "▸ " : "▾ ") + name;
        row.addEventListener("click", () => {
          if (state.collapsedFolders.has(folderPath)) state.collapsedFolders.delete(folderPath);
          else state.collapsedFolders.add(folderPath);
          renderFiles();
        });
        tree.append(row);
        if (!collapsed) renderNode(node.folders.get(name), depth + 1, folderPath);
      });
      node.files.forEach(path => {
        const row = document.createElement("button"); row.type = "button";
        row.className = "file-row" + (state.current?.path === path ? " selected" : "");
        row.style.paddingLeft = (7 + depth * 13) + "px";
        row.title = path;
        const icon = document.createElement("span"); icon.className = "file-icon"; icon.textContent = fileIcon(path);
        const name = document.createElement("span"); name.className = "file-name"; name.textContent = path.split("/").at(-1);
        row.append(icon, name); row.addEventListener("click", () => openFile(path)); tree.append(row);
      });
    };
    renderNode(root, 0, "");
  };
  const refreshWorkspace = async () => {
    const result = await api("/api/code/workspace/");
    state.files = result.files || [];
    $("project-root").textContent = result.root || "SIFO local repository";
    $("status-git").textContent = (result.git?.branch_status || "Git status unavailable").split("\n")[0];
    $("bottom-content").dataset.git = result.git?.branch_status || "Git status unavailable";
    renderFiles();
    if (state.bottom === "git") renderBottom();
  };
  const updateLines = () => {
    const count = $("code-editor").value.split("\n").length;
    $("line-numbers").textContent = Array.from({ length: count }, (_, i) => i + 1).join("\n");
    $("line-numbers").scrollTop = $("code-editor").scrollTop;
  };
  const renderHighlight = () => {
    const source = $("code-editor").value;
    const language = state.current?.language || "";
    const keywords = language === "py"
      ? "and as assert async await break class continue def del elif else except False finally for from global if import in is lambda nonlocal not or pass raise return True try while with yield self"
      : "const let var function return if else for while do switch case break continue class extends new this super import export from as default async await try catch finally throw typeof instanceof interface type enum public private protected static readonly null undefined true false";
    const pattern = /(\/\/[^\n]*|#[^\n]*|\/\*[\s\S]*?\*\/|'(?:\\.|[^'\\])*'|"(?:\\.|[^"\\])*"|\`(?:\\.|[^\`\\])*\`|\b[A-Za-z_$][\w$]*\b|\b\d+(?:\.\d+)?\b)/g;
    const keywordSet = new Set(keywords.split(/\s+/));
    const slashComments = new Set(["js", "jsx", "ts", "tsx", "mjs", "cjs", "java", "c", "h", "cc", "cpp", "rs", "go", "php", "css", "scss"]);
    const hashComments = new Set(["py", "pyi", "sh", "bash", "yml", "yaml", "toml", "ini", "cfg"]);
    let html = "", cursor = 0, match;
    while ((match = pattern.exec(source)) !== null) {
      html += escapeHtml(source.slice(cursor, match.index));
      const token = match[0];
      let kind = "plain";
      if ((token.startsWith("//") && slashComments.has(language)) ||
          (token.startsWith("#") && hashComments.has(language)) ||
          token.startsWith("/*")) kind = "comment";
      else if (/^['"\`]/.test(token)) kind = "string";
      else if (/^\d/.test(token)) kind = "number";
      else if (keywords.split(/\s+/).includes(token)) kind = "keyword";
      else if (/^[A-Z][A-Z0-9_]*$/.test(token)) kind = "constant";
      html += '<span class="tok-' + kind + '">' + escapeHtml(token) + '</span>';
      cursor = pattern.lastIndex;
    }
    html += escapeHtml(source.slice(cursor));
    $("code-highlight").innerHTML = html + (source.endsWith("\n") ? " " : "");
    $("code-highlight").scrollTop = $("code-editor").scrollTop;
    $("code-highlight").scrollLeft = $("code-editor").scrollLeft;
  };
  const setDirty = (dirty) => {
    state.dirty = dirty;
    if (state.current) { state.current.content = $("code-editor").value; state.current.dirty = dirty; }
    $("dirty-state").textContent = dirty ? "● Unsaved changes" : "● Saved";
    $("dirty-state").classList.toggle("dirty", dirty);
    $("save-file").disabled = !state.sessionId || !state.current || !dirty;
    $("status-file").textContent = state.current ? state.current.path + (dirty ? " •" : "") : "No file selected";
    renderTabs();
  };
  const renderTabs = () => {
    const tabs = $("editor-tabs"); tabs.replaceChildren();
    state.openFiles.forEach(file => {
      const tab = document.createElement("button"); tab.type = "button";
      tab.className = "editor-tab" + (state.current?.path === file.path ? " active" : "");
      const icon = document.createElement("span"); icon.textContent = fileIcon(file.path);
      const name = document.createElement("span"); name.textContent = file.path.split("/").at(-1);
      const close = document.createElement("span"); close.className = "tab-close"; close.textContent = "×"; close.title = "Close tab";
      close.addEventListener("click", event => { event.stopPropagation(); closeTab(file.path); });
      tab.append(icon, name, close); tab.addEventListener("click", () => activateTab(file.path)); tabs.append(tab);
    });
    if (!state.openFiles.length) tabs.innerHTML = '<div class="empty-tab">No file open</div>';
  };
  const closeTab = (path) => {
    const file = state.openFiles.find(item => item.path === path);
    if (!file) return;
    if (file.dirty && !confirm("Discard unsaved changes in " + path + "?")) return;
    const index = state.openFiles.indexOf(file);
    state.openFiles.splice(index, 1);
    if (state.current?.path === path) {
      state.current = null; state.dirty = false;
      if (state.openFiles.length) activateTab(state.openFiles[Math.max(0, index - 1)].path);
      else {
        $("code-editor").value = ""; $("code-editor").disabled = true;
        $("editor-empty").hidden = false; $("breadcrumbs").textContent = "Select a source file";
        $("status-file").textContent = "No file selected"; $("status-language").textContent = "UTF-8";
        $("dirty-state").textContent = "● Saved"; $("save-file").disabled = true;
        $("line-numbers").textContent = "1"; $("code-highlight").textContent = "";
        renderTabs(); renderFiles();
      }
    } else { renderTabs(); renderFiles(); }
  };
  const activateTab = (path) => {
    if (state.current) { state.current.content = $("code-editor").value; state.current.dirty = state.dirty; }
    const file = state.openFiles.find(item => item.path === path);
    if (!file) return;
    state.current = file;
    window.sifoMonaco?.setLanguage(file.language);
    window.sifoMonaco?.setDiagnostics(state.diagnostics?.path === file.path ? (state.diagnostics.diagnostics || []) : []);
    $("code-editor").value = file.content;
    $("code-editor").disabled = false;
    $("editor-empty").hidden = true;
    $("breadcrumbs").textContent = file.path;
    $("status-file").textContent = file.path;
    $("status-language").textContent = (file.language || "text").toUpperCase() + " · UTF-8";
    updateLines(); renderHighlight(); setDirty(!!file.dirty); renderTabs(); renderFiles();
  };
  const openFile = async (path) => {
    if (state.current) { state.current.content = $("code-editor").value; state.current.dirty = state.dirty; }
    const existing = state.openFiles.find(item => item.path === path);
    if (existing) { activateTab(path); return; }
    try {
      const result = await api("/api/code/file/read/?path=" + encodeURIComponent(path));
      state.openFiles.push({ ...result, dirty: false });
      activateTab(result.path);
      log("Opened " + result.path);
    } catch (error) { toast(error.message, true); }
  };
  const saveFile = async () => {
    if (!state.current || !state.sessionId) { toast("Start a coding session before saving.", true); return; }
    try {
      const result = await post("/api/code/file/save/", {
        path: state.current.path, content: $("code-editor").value,
        expected_sha256: state.current.sha256, session_id: state.sessionId
      });
      state.current = { ...result, dirty: false };
      state.openFiles = state.openFiles.map(file => file.path === result.path ? state.current : file);
      setDirty(false);
      toast(result.orchestration_sync_pending ? "Saved; primary ledger sync is pending" : "Saved and recorded in Working SQLite");
      log("Saved " + result.path + " · snapshot recorded before and after edit.");
      await refreshWorkspace();
    } catch (error) { toast(error.message, true); log("Save failed: " + error.message, "error"); }
  };
  const escapeHtml = (value) => String(value).replace(/[&<>"']/g, ch => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[ch]));
  const renderModels = () => {
    const q = $("agent-search").value.trim().toLowerCase();
    const list = $("agent-list"); list.replaceChildren();
    const filtered = state.models.filter(model => (model.label + " " + model.value).toLowerCase().includes(q));
    filtered.forEach(model => {
      const label = document.createElement("label"); label.className = "agent-option";
      const checkbox = document.createElement("input"); checkbox.type = "checkbox"; checkbox.checked = state.selected.includes(model.value);
      checkbox.addEventListener("change", () => {
        if (checkbox.checked && state.selected.length >= 8) { checkbox.checked = false; toast("Maximum 8 AI agents.", true); return; }
        state.selected = checkbox.checked ? [...state.selected, model.value] : state.selected.filter(x => x !== model.value);
        try { localStorage.setItem("sifo-code-models", JSON.stringify(state.selected)); } catch {}
        renderModels();
      });
      const copy = document.createElement("span"); copy.className = "agent-copy";
      const strong = document.createElement("b"); strong.textContent = model.label;
      const small = document.createElement("small"); small.textContent = model.value;
      copy.append(strong, small); label.append(checkbox, copy); list.append(label);
    });
    if (!filtered.length) list.innerHTML = '<div class="muted">No matching models.</div>';
    $("agent-count").textContent = state.selected.length + " selected";
    const summary = $("chat-agent-summary");
    if (summary) summary.textContent = state.selected.length + " AI selected";
  };
  const selectNoTokenModels = () => {
    const localModels = state.models.filter(model => model.value.startsWith("ollama::"));
    state.selected = localModels.slice(0, 8).map(model => model.value);
    try { localStorage.setItem("sifo-code-models", JSON.stringify(state.selected)); } catch {}
    renderModels();
    if (state.selected.length < 2) {
      toast("No-token mode needs at least two installed Ollama models. Install more local models or disable this mode to use configured cloud providers.", true);
      return false;
    }
    toast(state.selected.length + " local AI models selected · no cloud API key used");
    log("No-token mode selected local Ollama models only.");
    return true;
  };
  const loadModels = async () => {
    const data = await api("/api/debat/otak/");
    state.models = (data.otak || []).map(value => ({ value, label: data.labels?.[value] || value }));
    try { const saved = JSON.parse(localStorage.getItem("sifo-code-models") || "[]"); state.selected = Array.isArray(saved) ? saved.filter(value => state.models.some(model => model.value === value)).slice(0, 8) : []; } catch {}
    renderModels();
  };
  const renderChat = (data = {}) => {
    const host = $("chat-messages");
    if (!host) return;
    host.replaceChildren();
    state.chatHistory.forEach(item => {
      const bubble = document.createElement("article");
      bubble.className = "chat-message user";
      const label = document.createElement("span"); label.className = "chat-message-label"; label.textContent = "YOU";
      const body = document.createElement("div"); body.className = "chat-message-body"; body.textContent = item.text;
      bubble.append(label, body); host.append(bubble);
    });
    const transcript = data.transkrip || state.chatTranscript || [];
    transcript.forEach(item => {
      const bubble = document.createElement("article");
      bubble.className = "chat-message assistant";
      const label = document.createElement("span"); label.className = "chat-message-label";
      label.textContent = (item.nama || item.model || "AI AGENT") + (item.ronde ? " · ROUND " + item.ronde : "");
      const body = document.createElement("div"); body.className = "chat-message-body";
      body.textContent = item.teks || item.content || item.error || "";
      bubble.append(label, body); host.append(bubble);
    });
    if (!state.chatHistory.length && !transcript.length) {
      const welcome = document.createElement("div"); welcome.className = "chat-welcome";
      const mark = document.createElement("span"); mark.className = "chat-welcome-icon"; mark.textContent = "✧";
      const copy = document.createElement("div");
      const title = document.createElement("strong"); title.textContent = "SIFO AI Coding Chat";
      const desc = document.createElement("p"); desc.textContent = "Select multiple AI models in the right panel and describe what you want to build.";
      copy.append(title, desc); welcome.append(mark, copy); host.append(welcome);
    }
    host.scrollTop = host.scrollHeight;
  };
  const renderFeed = (data) => {
    const feed = $("agent-feed"); feed.replaceChildren();
    const items = data.transkrip || [];
    state.chatTranscript = items;
    renderChat(data);
    items.forEach(item => {
      const card = document.createElement("article"); card.className = "feed-card";
      const head = document.createElement("div"); head.className = "feed-card-head";
      const who = document.createElement("b"); who.textContent = item.nama || item.model || "AI Agent";
      const meta = document.createElement("span"); meta.textContent = [item.role, item.ronde ? "Round " + item.ronde : "", item.vote].filter(Boolean).join(" · ");
      head.append(who, meta);
      const body = document.createElement("div"); body.className = "feed-card-body"; body.textContent = item.teks || item.content || item.error || "";
      card.append(head, body); feed.append(card);
    });
    if (!items.length) feed.innerHTML = '<div class="feed-empty">Waiting for the first agent response…</div>';
    state.latestAgentText = [...items].reverse().map(item => item.teks || item.content || "").find(value => value.trim()) || "";
    $("use-agent-patch").disabled = !state.latestAgentText.includes("diff --git");
    if (data.sintesis) $("decision-content").textContent = data.sintesis;
    $("save-decision").disabled = !data.sintesis;
    $("agent-status").textContent = String(data.status || "ready").toUpperCase();
    if (data.error) log("AI Collaborator: " + data.error, "error");
  };
  const extractAgentDiffs = (transcript) => {
    const diffs = [];
    const fence = String.fromCharCode(96).repeat(3);
    (Array.isArray(transcript) ? transcript : []).forEach(item => {
      const source = String(item.teks || item.content || "");
      const countBeforeItem = diffs.length;
      const pattern = new RegExp(fence + "[^\n]*\n([\\s\\S]*?)" + fence, "g");
      let match;
      while ((match = pattern.exec(source)) !== null) {
        const candidate = match[1].trim();
        if ((candidate.match(/^diff --git /gm) || []).length === 1 && candidate.includes("\n@@")) diffs.push(candidate);
      }
      if (diffs.length === countBeforeItem && source.includes("diff --git")) {
        const start = source.indexOf("diff --git");
        const candidate = source.slice(start).split(fence)[0].trim();
        if ((candidate.match(/^diff --git /gm) || []).length === 1 && candidate.includes("\n@@")) diffs.push(candidate);
      }
    });
    const seen = new Set();
    return diffs.filter(diff => { const key = diff.slice(0, 300) + diff.length; if (seen.has(key)) return false; seen.add(key); return true; });
  };
  const runAutoVerification = async () => {
    const results = [];
    const patchPaths = (state.lastAutoPatchPaths || []);
    const tasks = ["django-check", "python-compile", "code-studio-tests", "django-tests", "git-diff-check"];
    if (patchPaths.some(path => path.startsWith("frontend/"))) tasks.splice(3, 0, "frontend-build");
    for (const task of tasks) {
      try {
        const result = await post("/api/code/tasks/run/", { task, session_id: state.sessionId });
        results.push(result);
        const message = result.label + ": " + result.status + (result.returncode === null ? "" : " (exit " + result.returncode + ")");
        log(message, result.status === "passed" ? "info" : "error");
        state.output.unshift({ message, type: result.status === "passed" ? "info" : "error", time: new Date().toLocaleTimeString() });
        state.output = state.output.slice(0, 80);
        if (result.status !== "passed") break;
      } catch (error) {
        results.push({ label: task, status: "failed", output: error.message, returncode: 1 });
        log(task + ": " + error.message, "error");
        break;
      }
    }
    state.bottom = "output";
    document.querySelectorAll("[data-bottom]").forEach(x => x.classList.toggle("active", x.dataset.bottom === "output"));
    renderBottom();
    return results;
  };
  const startRepairDebate = async (prompt) => {
    const result = await post("/api/debat/mulai/", { topik: prompt, peserta: state.selected, ronde: $("coding-rounds").value });
    state.debateId = result.id;
    try { localStorage.setItem("sifo-code-debate", state.debateId); } catch {}
    $("run-team").disabled = true; $("pause-team").disabled = false;
    $("resume-team").disabled = true; $("stop-team").disabled = false;
    $("agent-status").textContent = "REPAIRING";
    $("agent-feed").innerHTML = '<div class="feed-empty">AI team is analyzing verification failures and preparing corrective patches…</div>';
    pollDebate();
  };
  const finishAutonomousCycle = async (data) => {
    if (!$("auto-code-enabled")?.checked || state.autoPipelineRunning) return;
    state.autoPipelineRunning = true;
    try {
      const diffs = extractAgentDiffs(data.transkrip || state.chatTranscript);
      if (!diffs.length) {
        log("Autonomous coding stopped: the AI team did not return a valid single-file unified diff.", "error");
        toast("AI team returned no applicable patch. Review the feed.", true);
        return;
      }
      if (diffs.length > 12) log("Patch batch limited to the first 12 single-file diffs.", "info");
      const selectedDiffs = diffs.slice(0, 12);
      const totalBytes = selectedDiffs.reduce((total, patch) => total + new TextEncoder().encode(patch).length, 0);
      if (totalBytes > 512 * 1024) throw new Error("Patch batch exceeds the 512 KiB safety limit.");
      state.lastAutoPatchPaths = selectedDiffs.map(patch => {
        const match = patch.match(/^diff --git a\/(.+) b\//m);
        return match ? match[1] : "";
      }).filter(Boolean);
      await startSession();
      let applied = 0;
      for (const patch of selectedDiffs) {
        try {
          const valid = await post("/api/code/patch/validate/", { patch });
          const result = await post("/api/code/patch/apply/", { patch, session_id: state.sessionId });
          applied += 1;
          log("Autonomous patch applied: " + result.path + " (" + valid.operation + ").");
        } catch (error) {
          log("Patch rejected; no change made for this diff: " + error.message, "error");
        }
      }
      if (!applied) {
        toast("No AI patch passed validation. Nothing was applied.", true);
        return;
      }
      await refreshWorkspace();
      const checks = await runAutoVerification();
      const failed = checks.find(item => item.status !== "passed");
      if (!failed) {
        state.autoRepairCycle = 0;
        $("agent-status").textContent = "VERIFIED";
        toast("Autonomous coding complete · " + applied + " patch(es) applied and checks passed");
        log("Autonomous coding cycle completed successfully.");
        return;
      }
      if (state.autoRepairCycle >= 2) {
        $("agent-status").textContent = "NEEDS REVIEW";
        toast("Checks still fail after 2 repair cycles. Review OUTPUT and agent feed.", true);
        return;
      }
      state.autoRepairCycle += 1;
      const failureReport = checks.map(item => "TASK: " + item.label + "\nSTATUS: " + item.status + "\nOUTPUT:\n" + String(item.output || "").slice(-12000)).join("\n\n");
      const repairPrompt = [
        "AUTONOMOUS CODING REPAIR CYCLE " + state.autoRepairCycle + " OF 2.",
        "The previous AI patches have been applied to the local workspace. Verification failed.",
        "Inspect current workspace files and relevant tests. Diagnose the actual failures, make the smallest correct fixes, and return each changed file as its own fenced single-file unified diff. Never combine multiple diff --git headers in one code block. Do not delete files, change file modes, or use binary patches.",
        "Verification output:\n" + failureReport,
        "Return actionable code diffs only for changes you can justify. Explain any remaining blocker."
      ].join("\n\n");
      state.autoPipelineRunning = false;
      await startRepairDebate(repairPrompt);
      return;
    } catch (error) {
      log("Autonomous coding pipeline failed: " + error.message, "error");
      toast("Autonomous coding stopped: " + error.message, true);
    } finally {
      state.autoPipelineRunning = false;
    }
  };
  const pollDebate = async () => {
    if (!state.debateId) return;
    try {
      const data = await api("/api/debat/status/?id=" + encodeURIComponent(state.debateId));
      renderFeed(data);
      if (!["jalan", "jeda", "menghentikan"].includes(data.status)) {
        clearTimeout(state.pollTimer); state.pollTimer = null;
        try { localStorage.removeItem("sifo-code-debate"); } catch {}
        state.debateId = "";
        $("run-team").disabled = false; $("pause-team").disabled = true; $("resume-team").disabled = true; $("stop-team").disabled = true;
        toast("AI collaboration " + data.status);
        log("AI collaboration ended: " + data.status);
        if (["selesai", "parsial", "completed", "done"].includes(data.status)) await finishAutonomousCycle(data);
      } else {
        $("pause-team").disabled = data.status !== "jalan"; $("resume-team").disabled = data.status !== "jeda";
        $("stop-team").disabled = data.status === "menghentikan";
        state.pollTimer = setTimeout(pollDebate, 2500);
      }
    } catch (error) {
      log("Status polling: " + error.message, "error");
      if (state.debateId) state.pollTimer = setTimeout(pollDebate, 4000);
    }
  };
  const runTeam = async () => {
    const goal = $("coding-goal").value.trim() || $("chat-input")?.value.trim() || "";
    if (!goal) { toast("Describe the coding mission first.", true); return; }
    if (state.debateId) { toast("The AI team is still working. Wait for this round to finish or stop it first.", true); return; }
    if (state.openFiles.some(file => file.dirty)) { toast("Save or close unsaved editor tabs before asking AI to review disk source.", true); return; }
    if ($("no-token-mode")?.checked && !selectNoTokenModels()) return;
    if (state.selected.length < 2) { toast("Select at least two AI models.", true); return; }
    try {
      state.autoRepairCycle = 0;
      state.chatHistory.push({ text: goal });
      $("chat-input").value = "";
      renderChat();
      await startSession();
      const prompt = [
        "CODE STUDIO MISSION — collaborate on the local SIFO-Super-Chat source.",
        "Active file: " + (state.current?.path || "not selected"),
        "User mission: " + goal,
        "Work sequentially as independent specialists. Inspect current source using the shared workspace tools and OpenCode Skills. Use LSP status/diagnostics and relevant tests where available.",
        "Operate as a coordinated autonomous vibecoding team: understand the requested outcome from repository context, inspect relevant files, agree on an implementation plan, delegate independent specialist reviews, cross-check findings, and implement the requested result rather than stopping at advice.",
        "The workspace exposes safe patch application and an allow-listed verification runner. Return actual implementation changes as separate fenced single-file unified diffs, one diff --git header per fenced block. Include every required source, test, template, style and documentation change. Do not output a multi-file diff in one block. Code Studio validates each patch, applies only safe text patches, then runs Django checks, Python compilation, Code Studio unit tests, the Django test suite and Git whitespace checks (plus a frontend production build when frontend files change). Failures are fed back for up to two repair cycles.",
        "Never claim a change was applied until the workspace confirms it. Do not propose deletion, binary changes, chmod/mode changes, secrets, database edits, dependency installation, arbitrary shell commands, or changes outside the project source workspace. Prefer minimal complete implementations and tests. Use OpenCode Skills, coding memory and LSP where available, but verify all assumptions against current files.",
        "Use relevant SIFO coding memory as reference, but verify it against current files."
      ].join("\n\n");
      const result = await post("/api/debat/mulai/", { topik: prompt, peserta: state.selected, ronde: $("coding-rounds").value });
      state.debateId = result.id;
      state.latestAgentText = ""; $("use-agent-patch").disabled = true;
      try { localStorage.setItem("sifo-code-debate", state.debateId); } catch {}
      $("run-team").disabled = true; $("pause-team").disabled = false; $("resume-team").disabled = true; $("stop-team").disabled = false;
      $("agent-status").textContent = "RUNNING";
      $("agent-feed").innerHTML = '<div class="feed-empty">AI team started. Agents will take turns…</div>';
      $("decision-content").textContent = "Waiting for the AI team synthesis…";
      pollDebate();
    } catch (error) { toast(error.message, true); $("run-team").disabled = false; $("stop-team").disabled = true; }
  };
  const stopTeam = async () => {
    if (!state.debateId) return;
    try { await post("/api/debat/hentikan/", { id: state.debateId }); $("stop-team").disabled = true; $("pause-team").disabled = true; $("resume-team").disabled = true; toast("Stop request sent"); }
    catch (error) { toast(error.message, true); }
  };
  const pauseTeam = async () => {
    if (!state.debateId) return;
    try { await post("/api/debat/jeda/", { id: state.debateId }); $("pause-team").disabled = true; $("resume-team").disabled = false; toast("AI team paused after current response"); }
    catch (error) { toast(error.message, true); }
  };
  const resumeTeam = async () => {
    if (!state.debateId) return;
    try { await post("/api/debat/lanjutkan/", { id: state.debateId }); $("pause-team").disabled = false; $("resume-team").disabled = true; toast("AI team resumed"); }
    catch (error) { toast(error.message, true); }
  };
  const loadTasks = async () => {
    const data = await api("/api/code/tasks/");
    state.tasks = data.tasks || [];
    const select = $("task-select"); select.replaceChildren();
    state.tasks.forEach(task => {
      const option = document.createElement("option"); option.value = task.id;
      option.textContent = task.label + (task.available ? "" : " (unavailable)");
      option.disabled = !task.available; select.append(option);
    });
    $("run-task").disabled = !state.tasks.some(task => task.available);
  };
  const runTask = async () => {
    const task = $("task-select").value;
    if (!task) { toast("No project task is available.", true); return; }
    const button = $("run-task"); button.disabled = true; button.textContent = "Running…";
    state.bottom = "output";
    document.querySelectorAll("[data-bottom]").forEach(x => x.classList.toggle("active", x.dataset.bottom === "output"));
    try {
      await startSession();
      const result = await post("/api/code/tasks/run/", { task, session_id: state.sessionId });
      const line = result.label + ": " + result.status + (result.returncode === null ? "" : " (exit " + result.returncode + ")") + (result.orchestration_sync_pending ? " · ledger sync pending" : "");
      log(line, result.status === "passed" ? "info" : "error");
      state.output.unshift({ message: result.output || "No output.", type: result.status === "passed" ? "info" : "error", time: new Date().toLocaleTimeString() });
      state.output = state.output.slice(0, 80);
      renderBottom();
      toast(line, result.status !== "passed");
    } catch (error) { log(error.message, "error"); toast(error.message, true); }
    finally { button.disabled = false; button.textContent = "Run task"; }
  };
  const createFile = async () => {
    const path = prompt("New source file path relative to the repository root (existing folders only):", "brain_app/new_module.py");
    if (path === null) return;
    if (!path.trim()) { toast("File path is required.", true); return; }
    try {
      await startSession();
      const result = await post("/api/code/file/create/", { path: path.trim(), content: "", session_id: state.sessionId });
      await refreshWorkspace();
      await openFile(result.path);
      toast("Created " + result.path + (result.orchestration_sync_pending ? " · ledger sync pending" : " · tracked in Working SQLite"));
      log("Created source file " + result.path);
    } catch (error) { toast(error.message, true); log("Create file failed: " + error.message, "error"); }
  };
  const runSourceSearch = async () => {
    const query = $("source-search").value.trim();
    if (!query) { toast("Enter a source search query.", true); return; }
    const results = $("search-results"); results.textContent = "Searching source files…";
    try {
      const data = await api("/api/code/search/?q=" + encodeURIComponent(query) + "&glob=" + encodeURIComponent($("search-glob").value.trim()));
      results.replaceChildren();
      if (!data.matches?.length) { results.textContent = "No matches found."; return; }
      data.matches.forEach(match => {
        const lines = match.split("\n"), header = lines.shift() || "";
        const split = header.lastIndexOf(":");
        const path = split > 0 ? header.slice(0, split) : header;
        const row = document.createElement("button"); row.type = "button"; row.className = "search-result";
        const title = document.createElement("b"); title.textContent = header;
        const snippet = document.createElement("pre"); snippet.textContent = lines.join("\n");
        row.append(title, snippet); row.addEventListener("click", () => openFile(path));
        results.append(row);
      });
      log("Source search found " + data.count + " matches.");
    } catch (error) { results.textContent = error.message; toast(error.message, true); }
  };
  const showGitDiff = async () => {
    const button = $("show-diff"); button.disabled = true;
    try {
      const path = state.current?.path || "";
      const data = await api("/api/code/git-diff/?path=" + encodeURIComponent(path));
      state.bottom = "git";
      document.querySelectorAll("[data-bottom]").forEach(x => x.classList.toggle("active", x.dataset.bottom === "git"));
      const content = $("bottom-content"); content.replaceChildren();
      const pre = document.createElement("pre"); pre.textContent = data.diff || "No unstaged diff for this file.";
      content.append(pre);
      if (data.truncated) log("Git diff output was truncated at 24,000 characters.");
    } catch (error) { toast(error.message, true); }
    finally { button.disabled = false; }
  };
  const loadLspStatus = async () => {
    try {
      const data = await api("/api/code/lsp/status/");
      const count = data.servers_available?.length || 0;
      $("status-lsp").textContent = "LSP " + count;
      $("status-lsp").title = count ? data.servers_available.map(item => item.id).join(", ") : "No language server executable detected";
    } catch (error) { $("status-lsp").textContent = "LSP ?"; $("status-lsp").title = error.message; }
  };
  const useLatestAgentPatch = () => {
    const source = state.latestAgentText || "";
    const fence = String.fromCharCode(96).repeat(3);
    let patch = "", cursor = 0;
    while (cursor < source.length) {
      const firstFence = source.indexOf(fence, cursor);
      if (firstFence < 0) break;
      const contentStart = source.indexOf("\n", firstFence);
      const endFence = contentStart >= 0 ? source.indexOf(fence, contentStart + 1) : -1;
      if (contentStart < 0 || endFence < 0) break;
      const candidate = source.slice(contentStart + 1, endFence).trim();
      if (candidate.includes("diff --git")) { patch = candidate; break; }
      cursor = endFence + fence.length;
    }
    if (!patch) {
      const start = source.indexOf("diff --git");
      if (start >= 0) {
        patch = source.slice(start).trim();
        const closeFence = patch.indexOf(fence);
        if (closeFence >= 0) patch = patch.slice(0, closeFence).trim();
      }
    }
    if (!patch) { toast("The latest AI response contains no unified diff.", true); return; }
    $("patch-input").value = patch;
    state.validatedPatch = ""; state.patchInfo = null; $("apply-patch").disabled = true;
    $("patch-status").textContent = "AI diff imported. Validate it before applying.";
    $("patch-input").focus();
  };

  const validatePatch = async () => {
    const patch = $("patch-input").value;
    if (!patch.trim()) { toast("Paste a unified diff first.", true); return; }
    if (state.openFiles.some(file => file.dirty)) { toast("Save or discard unsaved editor tabs before validating a disk patch.", true); return; }
    const button = $("validate-patch"); button.disabled = true; button.textContent = "Validating…";
    $("patch-status").textContent = "Checking path safety and git apply compatibility…";
    try {
      const result = await post("/api/code/patch/validate/", { patch });
      state.validatedPatch = patch; state.patchInfo = result;
      $("apply-patch").disabled = false;
      $("patch-status").textContent = "VALID · " + result.operation.toUpperCase() + " · " + result.path + " · Ready for explicit approval.";
      log("Patch validated for " + result.path);
    } catch (error) {
      state.validatedPatch = ""; state.patchInfo = null; $("apply-patch").disabled = true;
      $("patch-status").textContent = "INVALID · " + error.message;
      toast(error.message, true);
    } finally { button.disabled = false; button.textContent = "Validate patch"; }
  };
  const applyPatch = async () => {
    const patch = $("patch-input").value;
    if (!state.validatedPatch || patch !== state.validatedPatch || !state.patchInfo) {
      toast("Validate the exact patch again before applying.", true); $("apply-patch").disabled = true; return;
    }
    if (state.openFiles.some(file => file.dirty)) { toast("Save or discard unsaved editor tabs before applying a patch.", true); return; }
    if (!confirm("Apply the validated " + state.patchInfo.operation + " patch to " + state.patchInfo.path + "? A Working SQLite snapshot will be recorded.")) return;
    const button = $("apply-patch"); button.disabled = true; button.textContent = "Applying…";
    try {
      await startSession();
      const result = await post("/api/code/patch/apply/", { patch, session_id: state.sessionId });
      state.validatedPatch = ""; state.patchInfo = null;
      $("patch-input").value = ""; $("patch-status").textContent = "APPLIED · " + result.path + (result.orchestration_sync_pending ? " · primary ledger sync pending" : " · snapshots recorded");
      await refreshWorkspace();
      const existing = state.openFiles.find(file => file.path === result.path);
      if (existing) {
        Object.assign(existing, result, { dirty: false });
        if (state.current?.path === result.path) { state.current = null; state.dirty = false; activateTab(result.path); }
        else renderTabs();
      } else {
        await openFile(result.path);
      }
      log("Reviewed patch applied to " + result.path + " and recorded in Working SQLite.");
      toast("Patch applied · " + result.path);
    } catch (error) {
      $("patch-status").textContent = "APPLY FAILED · " + error.message;
      toast(error.message, true); log("Patch apply failed: " + error.message, "error");
    } finally { button.disabled = true; button.textContent = "Apply reviewed patch"; }
  };
  const saveDecision = async () => {
    const body = $("decision-content").textContent.trim();
    if (!body || body.startsWith("The team conclusion")) return;
    try {
      await post("/api/code/note/save/", { title: ($("coding-goal").value.trim() || "AI coding review").slice(0, 280), body });
      toast("Conclusion saved to Coding Notes SQLite + Git");
    } catch (error) { toast(error.message, true); }
  };
  const runDiagnostics = async () => {
    if (!state.current) { toast("Open a source file first.", true); return; }
    if (state.dirty) { toast("Save the active file before running LSP diagnostics.", true); return; }
    const targetPath = state.current.path;
    const button = $("run-diagnostics"); button.disabled = true; button.textContent = "Checking…";
    state.bottom = "problems";
    document.querySelectorAll("[data-bottom]").forEach(x => x.classList.toggle("active", x.dataset.bottom === "problems"));
    try {
      await startSession();
      const result = await api("/api/code/lsp/diagnostics/?path=" + encodeURIComponent(targetPath) + "&session_id=" + encodeURIComponent(state.sessionId));
      state.diagnostics = { ...result, path: targetPath };
      if (state.current?.path === targetPath) window.sifoMonaco?.setDiagnostics(state.diagnostics.diagnostics || []);
      renderBottom();
      const count = state.diagnostics.count ?? state.diagnostics.diagnostics?.length ?? 0;
      log("LSP diagnostics completed for " + state.current.path + " · " + count + " findings." + (state.diagnostics.orchestration_sync_pending ? " · ledger sync pending" : ""));
    } catch (error) {
      state.diagnostics = { error: error.message, path: targetPath };
      if (state.current?.path === targetPath) window.sifoMonaco?.clearDiagnostics();
      renderBottom(); log("LSP diagnostics failed: " + error.message, "error");
    } finally { button.disabled = false; button.textContent = "Run LSP diagnostics"; }
  };
  const renderBottom = () => {
    const chat = $("chat-workspace");
    const content = $("bottom-content");
    if (chat) chat.hidden = state.bottom !== "chat";
    content.hidden = state.bottom === "chat";
    if (state.bottom === "chat") { renderChat(); return; }
    content.replaceChildren();
    if (state.bottom === "git") {
      const pre = document.createElement("pre"); pre.textContent = content.dataset.git || "Git status unavailable"; content.append(pre);
    } else if (state.bottom === "output") {
      if (!state.output.length) content.textContent = "No output yet.";
      state.output.forEach(item => { const row = document.createElement("div"); row.className = "output-row " + item.type; row.textContent = item.time + "  " + item.message; content.append(row); });
    } else if (state.diagnostics) {
      const data = state.diagnostics;
      if (data.error) { content.textContent = data.error; return; }
      const summary = document.createElement("div"); summary.className = "muted";
      summary.textContent = data.server ? (data.server + " · " + (data.count ?? 0) + " diagnostics") : (data.status || "No diagnostic response. This does not prove the file is error-free.");
      content.append(summary);
      (data.diagnostics || []).forEach(item => {
        const row = document.createElement("div"); row.className = "output-row";
        const severity = ({1:"ERROR",2:"WARNING",3:"INFO",4:"HINT"})[item.severity] || "DIAGNOSTIC";
        const line = (item.range?.start?.line ?? 0) + 1;
        row.textContent = severity + " · line " + line + " · " + (item.message || "");
        content.append(row);
      });
    } else {
      const p = document.createElement("div"); p.className = "muted";
      p.textContent = "Run LSP diagnostics for the active file, or ask the AI team to inspect symbols, references, definitions and tests.";
      content.append(p);
    }
  };
  const showFind = () => {
    if (!state.current) { toast("Open a file first.", true); return; }
    $("editor-find").hidden = false; $("find-query").focus(); $("find-query").select();
  };
  const findNext = (reverse = false) => {
    const query = $("find-query").value;
    if (!query || !state.current) return;
    const editor = $("code-editor"), source = editor.value;
    let index;
    if (reverse) {
      const from = editor.selectionStart === editor.selectionEnd ? editor.selectionStart : editor.selectionStart;
      index = source.lastIndexOf(query, Math.max(0, from - 1));
      if (index < 0) index = source.lastIndexOf(query);
    } else {
      index = source.indexOf(query, editor.selectionEnd);
      if (index < 0) index = source.indexOf(query);
    }
    if (index < 0) { toast("No match found."); return; }
    editor.focus(); editor.setSelectionRange(index, index + query.length);
    const before = source.slice(0, index);
    const line = before.split("\n").length;
    const lineHeight = parseFloat(getComputedStyle(editor).lineHeight) || 20;
    editor.scrollTop = Math.max(0, (line - 3) * lineHeight);
  };
  const replaceCurrent = () => {
    const editor = $("code-editor"), query = $("find-query").value;
    if (!query) return;
    if (editor.value.slice(editor.selectionStart, editor.selectionEnd) !== query) {
      findNext(false);
      if (editor.value.slice(editor.selectionStart, editor.selectionEnd) !== query) return;
    }
    const start = editor.selectionStart, end = editor.selectionEnd;
    editor.setRangeText($("replace-query").value, start, end, "select");
    updateLines(); renderHighlight(); setDirty(true);
  };
  const replaceAll = () => {
    const query = $("find-query").value;
    if (!query) return;
    const source = $("code-editor").value;
    const count = source.split(query).length - 1;
    if (!count) { toast("No matches found."); return; }
    if (!confirm("Replace " + count + " occurrence(s) in the current editor buffer?")) return;
    $("code-editor").value = source.split(query).join($("replace-query").value);
    updateLines(); renderHighlight(); setDirty(true);
    toast("Replaced " + count + " occurrence(s).");
  };
  const goToLine = () => {
    if (!state.current) return;
    const value = prompt("Go to line number:", "1");
    if (value === null) return;
    const requested = Math.max(1, Math.min(Number.parseInt(value, 10) || 1, $("code-editor").value.split("\n").length));
    const lines = $("code-editor").value.split("\n");
    const offset = lines.slice(0, requested - 1).reduce((total, line) => total + line.length + 1, 0);
    $("code-editor").focus(); $("code-editor").setSelectionRange(offset, offset);
    const lineHeight = parseFloat(getComputedStyle($("code-editor")).lineHeight) || 20;
    $("code-editor").scrollTop = Math.max(0, (requested - 3) * lineHeight);
  };
  const toggleWrap = () => {
    const enabled = $("editor-surface").classList.toggle("wrap");
    $("toggle-wrap").setAttribute("aria-pressed", String(enabled));
  };
  const editorKeydown = (event) => {
    const editor = $("code-editor");
    if (event.key === "Tab") {
      event.preventDefault();
      const start = editor.selectionStart, end = editor.selectionEnd, source = editor.value;
      if (start === end) {
        editor.setRangeText("    ", start, end, "end");
      } else {
        const lineStart = source.lastIndexOf("\n", start - 1) + 1;
        const nextBreak = source.indexOf("\n", end);
        const lineEnd = nextBreak < 0 ? source.length : nextBreak;
        const block = source.slice(lineStart, lineEnd);
        const changed = event.shiftKey
          ? block.replace(/^ {1,4}/gm, "")
          : block.replace(/^/gm, "    ");
        editor.setRangeText(changed, lineStart, lineEnd, "select");
      }
      updateLines(); renderHighlight(); setDirty(true); return;
    }
    if (event.key === "Enter" && !event.shiftKey) {
      const before = editor.value.slice(0, editor.selectionStart);
      const line = before.slice(before.lastIndexOf("\n") + 1);
      const indent = (line.match(/^\s*/) || [""])[0];
      event.preventDefault();
      editor.setRangeText("\n" + indent, editor.selectionStart, editor.selectionEnd, "end");
      updateLines(); renderHighlight(); setDirty(true);
    }
  };
  const buildDeterministicPlan = async () => {
    const command = $("deterministic-command").value.trim();
    if (!command) { toast("Enter a supported deterministic command.", true); return; }
    $("deterministic-plan-button").disabled = true;
    $("deterministic-status").textContent = "Parsing command and building a local JSON plan…";
    try {
      const result = await post("/api/code/deterministic/", { action: "plan", command });
      state.deterministicPlan = result.plan;
      state.deterministicPlanKind = "command";
      state.deterministicSpec = null;
      $("deterministic-plan-preview").textContent = JSON.stringify(result.plan, null, 2);
      $("deterministic-plan-preview").hidden = false;
      $("deterministic-execute-button").disabled = !state.sessionId;
      $("deterministic-status").textContent = "Plan ready. Review every target and operation. No AI provider was called.";
      log("Deterministic plan created locally; AI calls: 0.");
    } catch (error) {
      state.deterministicPlan = null;
      $("deterministic-plan-preview").textContent = "";
      $("deterministic-plan-preview").hidden = true;
      $("deterministic-execute-button").disabled = true;
      $("deterministic-status").textContent = "Plan failed: " + error.message;
      toast(error.message, true);
    } finally { $("deterministic-plan-button").disabled = false; }
  };
  const startDeterministicWizard = async () => {
    $("deterministic-wizard-start").disabled = true;
    try {
      const result = await post("/api/code/deterministic/", { action: "wizard_start" });
      state.deterministicWizard = result;
      $("deterministic-wizard-question").textContent = result.question;
      $("deterministic-wizard-question").hidden = false;
      $("deterministic-wizard-answer").hidden = false;
      $("deterministic-wizard-answer").value = "";
      $("deterministic-wizard-next").hidden = false;
      $("deterministic-wizard-step").textContent = "Pertanyaan 1 dari " + result.total_steps;
      $("deterministic-wizard-answer").focus();
    } catch (error) { toast(error.message, true); }
    finally { $("deterministic-wizard-start").disabled = false; }
  };
  const answerDeterministicWizard = async () => {
    if (!state.deterministicWizard || !state.deterministicWizard.step) return;
    $("deterministic-wizard-next").disabled = true;
    try {
      const result = await post("/api/code/deterministic/", {
        action: "wizard_answer", step: state.deterministicWizard.step,
        spec: state.deterministicWizard.spec,
        answer: $("deterministic-wizard-answer").value.trim()
      });
      state.deterministicWizard = result;
      $("deterministic-wizard-question").textContent = result.question;
      $("deterministic-wizard-answer").value = "";
      if (result.done) {
        $("deterministic-spec").value = JSON.stringify(result.spec, null, 2);
        $("deterministic-wizard-answer").hidden = true;
        $("deterministic-wizard-next").hidden = true;
        $("deterministic-wizard-step").textContent = "Kebutuhan aplikasi sudah dicatat. SIFO sedang menyiapkan rencana.";
        log("Ringkasan kebutuhan aplikasi selesai; detail teknis disusun otomatis.");
        await buildDeterministicSpecPlan();
      } else {
        $("deterministic-wizard-step").textContent = "Pertanyaan " + result.step_number + " dari " + result.total_steps;
        $("deterministic-wizard-answer").focus();
      }
    } catch (error) {
      $("deterministic-wizard-question").textContent = error.message;
      toast(error.message, true);
    } finally { $("deterministic-wizard-next").disabled = false; }
  };
  const buildDeterministicSpecPlan = async () => {
    let spec;
    try { spec = JSON.parse($("deterministic-spec").value); }
    catch (error) { toast("JSON specification invalid: " + error.message, true); return; }
    $("deterministic-spec-plan-button").disabled = true;
    $("deterministic-status").textContent = "Validating neutral specification and rendering the selected language pack…";
    try {
      const result = await post("/api/code/deterministic/", { action: "plan_spec", spec });
      state.deterministicPlan = result.plan;
      state.deterministicPlanKind = "spec";
      state.deterministicSpec = spec;
      $("deterministic-plan-preview").textContent = JSON.stringify(result.plan, null, 2);
      $("deterministic-plan-preview").hidden = false;
      $("deterministic-execute-button").disabled = !state.sessionId;
      $("deterministic-status").textContent = "Neutral spec validated. Review every generated path and file before execution. No AI was called.";
      log("Language-neutral JSON specification rendered by shared Jinja engine; AI calls: 0.");
    } catch (error) {
      state.deterministicPlan = null;
      state.deterministicSpec = null;
      $("deterministic-plan-preview").hidden = true;
      $("deterministic-execute-button").disabled = true;
      $("deterministic-status").textContent = "Specification rejected: " + error.message;
      toast(error.message, true);
    } finally { $("deterministic-spec-plan-button").disabled = false; }
  };
  const executeDeterministicPlan = async () => {
    if (!state.deterministicPlan) { toast("Build a plan first.", true); return; }
    if (!state.sessionId) { toast("Start a coding session first.", true); return; }
    const paths = (state.deterministicPlan.operations || []).map(item => item.path).join("\n");
    if (!confirm("Execute this reviewed no-AI plan?\n\n" + paths + "\n\nExisting files will not be overwritten.")) return;
    $("deterministic-execute-button").disabled = true;
    $("deterministic-status").textContent = "Executing deterministic file operations…";
    try {
      const executePayload = {
        action: "execute", plan: state.deterministicPlan,
        session_id: state.sessionId, confirmed: true,
        plan_kind: state.deterministicPlanKind
      };
      if (state.deterministicPlanKind === "spec") executePayload.spec = state.deterministicSpec;
      else executePayload.command = $("deterministic-command").value.trim();
      const result = await post("/api/code/deterministic/", executePayload);
      state.deterministicPlan = null;
      $("deterministic-plan-preview").textContent = JSON.stringify(result, null, 2);
      const validationFailed = result.status === "validation_failed";
      const runFailed = result.status === "run_failed";
      const executionFailed = validationFailed || runFailed;
      $("deterministic-status").textContent = (validationFailed ? "Files were generated, but validation needs attention. " :
        runFailed ? "Validation passed, but the bounded app run failed. " : result.message + " ") +
        (result.orchestration_sync_pending ? "SQLite synchronization or post-repair audit is pending; inspect orchestration status." : "");
      log("Deterministic engine wrote " + (result.written || []).length + " file(s); validation: " +
        (result.validation?.status || "not run") + "; run: " + (result.run?.status || "not requested") +
        "; AI calls: 0.", executionFailed ? "error" : "info");
      if (result.validation || result.run) $("deterministic-plan-preview").textContent = JSON.stringify({validation: result.validation, run: result.run}, null, 2);
      await refreshWorkspace();
      toast(validationFailed ? "Generated files need validation fixes" : runFailed ? "App run failed; inspect output" : "Deterministic coding completed", executionFailed);
    } catch (error) {
      $("deterministic-status").textContent = "Execution stopped: " + error.message;
      toast(error.message, true);
    } finally {
      $("deterministic-execute-button").disabled = !state.sessionId || !state.deterministicPlan;
    }
  };
  const init = async () => {
    // Require explicit opt-in on every page load, even if the browser restores form state.
    const autoCodeToggle = $("auto-code-enabled");
    if (autoCodeToggle) autoCodeToggle.checked = false;
    try {
      const monacoReady = await Promise.race([
        Promise.resolve(window.sifoMonacoReady).catch(error => { throw error; }),
        new Promise(resolve => setTimeout(() => resolve(false), 5000))
      ]);
      if (monacoReady === false) log("Monaco CDN did not respond in time; continuing with the built-in editor. Workspace and AI loading are not blocked.", "error");
    } catch (error) { log("Monaco could not initialize; using the built-in fallback editor: " + error.message, "error"); }
    try {
      const stored = localStorage.getItem("sifo-code-session");
      if (stored) setSession(stored);
      const debate = localStorage.getItem("sifo-code-debate");
      if (debate) { state.debateId = debate; $("run-team").disabled = true; $("stop-team").disabled = false; }
    } catch {}
    const startupJobs = [
      ["workspace/file explorer", refreshWorkspace],
      ["online and local AI models", loadModels],
      ["project tasks", loadTasks],
      ["LSP status", loadLspStatus]
    ];
    await Promise.all(startupJobs.map(async ([label, job]) => {
      try {
        await job();
        log("Code Studio " + label + " loaded.");
      } catch (error) {
        log("Code Studio " + label + " failed: " + error.message, "error");
        if (label === "workspace/file explorer") {
          $("file-tree").innerHTML = '<div class="muted tree-empty">File explorer failed to load: ' + escapeHtml(error.message) + '. Use Refresh to retry.</div>';
        } else if (label === "online and local AI models") {
          $("agent-list").innerHTML = '<div class="muted">AI model list failed to load: ' + escapeHtml(error.message) + '. Reload the model list to retry.</div>';
        }
      }
    }));
    if (state.sessionId) {
      try {
        const session = await api("/api/code/session/status/?session_id=" + encodeURIComponent(state.sessionId));
        if (!session.active) { setSession(""); log("A previously stored coding session is no longer active. Start a new session to save changes."); }
      } catch (error) { log("Could not verify the restored coding session: " + error.message, "error"); }
    }
    if (state.sessionId) {
      $("session-state").textContent = "SESSION ID RESTORED";
      log("A previous local coding session ID was restored. Finish it when the work is complete.");
    }
    if (state.debateId) pollDebate();
  };
  $("deterministic-plan-button").addEventListener("click", buildDeterministicPlan);
  $("deterministic-spec-plan-button").addEventListener("click", buildDeterministicSpecPlan);
  $("deterministic-wizard-start").addEventListener("click", startDeterministicWizard);
  $("deterministic-wizard-next").addEventListener("click", answerDeterministicWizard);
  $("deterministic-wizard-answer").addEventListener("keydown", event => { if (event.key === "Enter") answerDeterministicWizard(); });
  $("deterministic-execute-button").addEventListener("click", executeDeterministicPlan);
  $("deterministic-command").addEventListener("keydown", event => { if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); buildDeterministicPlan(); } });
  $("file-filter").addEventListener("input", renderFiles);
  $("run-search").addEventListener("click", runSourceSearch);
  $("source-search").addEventListener("keydown", event => { if (event.key === "Enter") runSourceSearch(); });
  $("agent-search").addEventListener("input", renderModels);
  const sendChat = () => {
    const message = $("chat-input").value.trim();
    if (!message) { toast("Write a coding request first.", true); return; }
    if (state.selected.length < 2) { toast("Select at least two AI models in the right panel.", true); document.querySelector('[data-panel="agents"]').click(); return; }
    $("coding-goal").value = message;
    runTeam();
  };
  $("chat-send").addEventListener("click", sendChat);
  $("chat-input").addEventListener("keydown", event => {
    if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); sendChat(); }
  });
  $("code-editor").addEventListener("input", () => { updateLines(); renderHighlight(); setDirty(true); });
  $("code-editor").addEventListener("scroll", () => { $("line-numbers").scrollTop = $("code-editor").scrollTop; $("code-highlight").scrollTop = $("code-editor").scrollTop; $("code-highlight").scrollLeft = $("code-editor").scrollLeft; });
  $("save-file").addEventListener("click", saveFile);
  $("find-in-file").addEventListener("click", showFind);
  $("find-next").addEventListener("click", () => findNext(false));
  $("find-query").addEventListener("keydown", event => { if (event.key === "Enter") findNext(event.shiftKey); });
  $("replace-current").addEventListener("click", replaceCurrent);
  $("replace-all").addEventListener("click", replaceAll);
  $("close-find").addEventListener("click", () => { $("editor-find").hidden = true; $("code-editor").focus(); });
  $("go-to-line").addEventListener("click", goToLine);
  $("toggle-wrap").addEventListener("click", toggleWrap);
  $("code-editor").addEventListener("keydown", editorKeydown);
  $("start-session").addEventListener("click", () => startSession().catch(e => toast(e.message, true)));
  $("finish-session").addEventListener("click", () => finishSession().catch(e => toast(e.message, true)));
  $("refresh-workspace").addEventListener("click", () => refreshWorkspace().catch(e => toast(e.message, true)));
  $("new-file").addEventListener("click", createFile);
  $("run-team").addEventListener("click", runTeam);
  $("stop-team").addEventListener("click", stopTeam);
  $("pause-team").addEventListener("click", pauseTeam);
  $("resume-team").addEventListener("click", resumeTeam);
  $("run-task").addEventListener("click", runTask);
  $("show-diff").addEventListener("click", showGitDiff);
  $("save-decision").addEventListener("click", saveDecision);
  $("validate-patch").addEventListener("click", validatePatch);
  $("use-agent-patch").addEventListener("click", useLatestAgentPatch);
  $("apply-patch").addEventListener("click", applyPatch);
  $("patch-input").addEventListener("input", () => { state.validatedPatch = ""; state.patchInfo = null; $("apply-patch").disabled = true; $("patch-status").textContent = "Patch changed. Validate it again before applying."; });
  $("run-diagnostics").addEventListener("click", runDiagnostics);
  $("toggle-bottom").addEventListener("click", () => $("bottom-content").classList.toggle("hidden"));
  $("collapse-explorer").addEventListener("click", () => $("code-studio").classList.toggle("explorer-collapsed"));
  document.querySelectorAll("[data-bottom]").forEach(button => button.addEventListener("click", () => {
    state.bottom = button.dataset.bottom;
    document.querySelectorAll("[data-bottom]").forEach(x => x.classList.toggle("active", x === button));
    renderBottom();
  }));
  document.querySelectorAll("[data-panel]").forEach(button => button.addEventListener("click", () => {
    document.querySelectorAll("[data-panel]").forEach(x => x.classList.toggle("active", x === button));
    $("code-studio").classList.toggle("mobile-explorer-open", button.dataset.panel === "explorer" || button.dataset.panel === "search");
    $("explorer-tools").hidden = button.dataset.panel !== "explorer";
    $("search-tools").hidden = button.dataset.panel !== "search";
    $("file-tree").hidden = button.dataset.panel === "search";
    if (button.dataset.panel === "agents") $("coding-goal").focus();
    else if (button.dataset.panel === "search") $("source-search").focus();
    else if (button.dataset.panel === "source") { state.bottom = "git"; document.querySelector('[data-bottom="git"]').click(); }
    else if (button.dataset.panel === "explorer") $("file-filter").focus();
  }));
  document.addEventListener("keydown", event => {
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "s") { event.preventDefault(); saveFile(); }
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "p") { event.preventDefault(); document.querySelector('[data-panel="explorer"]').click(); $("file-filter").focus(); }
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "f") { event.preventDefault(); showFind(); }
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "g") { event.preventDefault(); goToLine(); }
    if (event.altKey && event.key.toLowerCase() === "z") { event.preventDefault(); toggleWrap(); }
  });
  window.addEventListener("pagehide", () => { if (state.pollTimer) clearTimeout(state.pollTimer); });
  init();
})();
