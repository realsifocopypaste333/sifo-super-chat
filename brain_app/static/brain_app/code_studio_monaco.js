(() => {
  "use strict";
  const ready = new Promise((resolve, reject) => {
    const loader = document.createElement("script");
    loader.src = "https://cdn.jsdelivr.net/npm/monaco-editor@0.52.2/min/vs/loader.js";
    loader.onload = () => {
      const vsBase = "https://cdn.jsdelivr.net/npm/monaco-editor@0.52.2/min/vs";
      window.MonacoEnvironment = { getWorkerUrl: () => "data:text/javascript;charset=utf-8," + encodeURIComponent('self.MonacoEnvironment={baseUrl:"' + vsBase + '/"};importScripts("' + vsBase + '/base/worker/workerMain.js");') };
      window.require.config({ paths: { vs: vsBase } });
      window.require(["vs/editor/editor.main"], () => {
        const textarea = document.getElementById("code-editor");
        const surface = document.getElementById("editor-surface");
        if (!textarea || !surface) return resolve(false);
        const host = document.createElement("div");
        host.id = "monaco-host";
        host.setAttribute("aria-label", "SIFO Monaco code editor");
        surface.append(host);
        const editor = monaco.editor.create(host, {
          value: "",
          language: "plaintext",
          theme: "vs-dark",
          automaticLayout: true,
          readOnly: true,
          minimap: { enabled: true, scale: 1 },
          fontFamily: "'JetBrains Mono', 'Cascadia Code', Consolas, monospace",
          fontSize: 13,
          lineHeight: 21,
          tabSize: 4,
          insertSpaces: true,
          scrollBeyondLastLine: false,
          smoothScrolling: true,
          cursorSmoothCaretAnimation: "on",
          cursorBlinking: "smooth",
          bracketPairColorization: { enabled: true },
          guides: { indentation: true, bracketPairs: "active" },
          stickyScroll: { enabled: true },
          folding: true,
          foldingHighlight: true,
          renderWhitespace: "selection",
          wordWrap: "off",
          padding: { top: 10, bottom: 10 },
          suggest: { preview: true, showWords: true },
          inlineSuggest: { enabled: true },
          parameterHints: { enabled: true },
          quickSuggestions: { other: true, comments: false, strings: true }
        });
        let syncing = false;
        const model = () => editor.getModel();
        const offset = (position) => model().getOffsetAt(position);
        const position = (index) => model().getPositionAt(Math.max(0, Math.min(index, model().getValueLength())));
        Object.defineProperties(textarea, {
          value: { configurable: true, get: () => editor.getValue(), set: value => { syncing = true; editor.setValue(String(value ?? "")); syncing = false; } },
          disabled: { configurable: true, get: () => editor.getOption(monaco.editor.EditorOption.readOnly), set: value => editor.updateOptions({ readOnly: !!value }) },
          selectionStart: { configurable: true, get: () => offset(editor.getSelection()?.getStartPosition() || editor.getPosition()), set: value => { const p = position(value); editor.setSelection(new monaco.Selection(p.lineNumber,p.column,p.lineNumber,p.column)); } },
          selectionEnd: { configurable: true, get: () => offset(editor.getSelection()?.getEndPosition() || editor.getPosition()) },
          scrollTop: { configurable: true, get: () => editor.getScrollTop(), set: value => editor.setScrollTop(value) },
          scrollLeft: { configurable: true, get: () => editor.getScrollLeft(), set: value => editor.setScrollLeft(value) }
        });
        textarea.focus = () => editor.focus();
        textarea.setSelectionRange = (start, end) => {
          const a = position(start), b = position(end);
          editor.setSelection(new monaco.Selection(a.lineNumber,a.column,b.lineNumber,b.column));
          editor.revealPositionInCenter(a);
        };
        textarea.setRangeText = (replacement, start, end, mode = "preserve") => {
          const a = position(start), b = position(end);
          editor.executeEdits("sifo-edit", [{ range: new monaco.Range(a.lineNumber,a.column,b.lineNumber,b.column), text: replacement, forceMoveMarkers: true }]);
          const cursor = start + replacement.length;
          textarea.setSelectionRange(mode === "select" ? start : cursor, mode === "select" ? cursor : cursor);
        };
        textarea.style.display = "none";
        document.getElementById("line-numbers").style.display = "none";
        document.getElementById("code-highlight").style.display = "none";
        editor.onDidChangeModelContent(() => {
          if (!syncing) textarea.dispatchEvent(new Event("input", { bubbles: true }));
        });
        window.sifoMonaco = {
          editor,
          setLanguage: name => monaco.editor.setModelLanguage(model(), ({
            py:"python",js:"javascript",jsx:"javascript",ts:"typescript",tsx:"typescript",html:"html",css:"css",json:"json",md:"markdown",yml:"yaml",yaml:"yaml",sh:"shell",sql:"sql",xml:"xml",go:"go",rs:"rust",java:"java"
          })[String(name || "").toLowerCase()] || "plaintext"),
          layout: () => editor.layout()
        };
        resolve(true);
      }, reject);
    };
    loader.onerror = () => resolve(false);
    document.head.append(loader);
  });
  window.sifoMonacoReady = ready;
})();