import React, { useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import "./style.css";

const MIN_HEADER = 28;
const MAX_HEADER = 240;
const DEFAULT_HEADER = 72;
const STORAGE_KEY = "sifo-header-height-v3";

function getSavedHeight() {
  try {
    const saved = Number(localStorage.getItem(STORAGE_KEY));
    return Number.isFinite(saved) && saved >= MIN_HEADER
      ? Math.min(MAX_HEADER, saved)
      : DEFAULT_HEADER;
  } catch {
    return DEFAULT_HEADER;
  }
}

function App() {
  const [height, setHeight] = useState(getSavedHeight);
  const headerRef = useRef(null);
  const dragRef = useRef(null);

  const saveHeight = (value) => {
    setHeight(value);
    try {
      localStorage.setItem(STORAGE_KEY, String(value));
    } catch {
      // The header still works for this session if storage is unavailable.
    }
  };

  const startResize = (event) => {
    if (event.button !== 0 || dragRef.current) return;
    event.preventDefault();

    const startHeight = headerRef.current?.getBoundingClientRect().height ?? height;
    const startY = event.clientY;
    const pointerId = event.pointerId;
    dragRef.current = { startHeight, startY, pointerId };

    const onMove = (moveEvent) => {
      if (moveEvent.pointerId !== pointerId) return;
      moveEvent.preventDefault();
      const next = Math.max(
        MIN_HEADER,
        Math.min(MAX_HEADER, Math.round(startHeight + moveEvent.clientY - startY))
      );
      // Update React state while dragging so the header and every child
      // component resize together instead of changing an empty outer frame.
      setHeight(next);
    };

    const onEnd = (endEvent) => {
      if (endEvent.pointerId !== pointerId) return;
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("pointerup", onEnd);
      window.removeEventListener("pointercancel", onEnd);
      dragRef.current = null;

      const finalHeight = Math.max(
        MIN_HEADER,
        Math.min(MAX_HEADER, Math.round(headerRef.current?.getBoundingClientRect().height ?? height))
      );
      saveHeight(finalHeight);
    };

    window.addEventListener("pointermove", onMove, { passive: false });
    window.addEventListener("pointerup", onEnd);
    window.addEventListener("pointercancel", onEnd);
  };

  const resizeWithKeyboard = (event) => {
    if (event.key !== "ArrowUp" && event.key !== "ArrowDown") return;
    event.preventDefault();
    const delta = event.key === "ArrowDown" ? 8 : -8;
    saveHeight(Math.max(MIN_HEADER, Math.min(MAX_HEADER, height + delta)));
  };

  return (
    <main className="app-shell">
      <header
        className="topbar"
        ref={headerRef}
        style={{ height: height + "px", "--header-size": height + "px" }}
      >
        <div className="header-content">
          <div className="brand" aria-label="SIFO">
            <span className="brand-mark">S</span>
            <span className="brand-name">SIFO</span>
          </div>

          <div className="header-center">
            <span className="eyebrow"><i className="status-dot" /> SYSTEM ONLINE</span>
            <h1>NEURAL INTERFACE <span>3D</span></h1>
          </div>

          <div className="engine-status">
            <span className="engine-orb" />
            <span className="engine-label">LOCAL AI CORE</span>
          </div>
        </div>

        <div
          className="topbar-resizer"
          role="separator"
          tabIndex={0}
          aria-label="Tarik batas bawah header untuk memperbesar atau memperkecil seluruh isi header. Gunakan tombol panah atas dan bawah."
          aria-orientation="horizontal"
          aria-valuemin={MIN_HEADER}
          aria-valuemax={MAX_HEADER}
          aria-valuenow={height}
          title="Tarik batas ini ke atas atau ke bawah"
          onPointerDown={startResize}
          onKeyDown={resizeWithKeyboard}
        >
          <span className="resize-grip" />
        </div>
      </header>
      <section className="workspace-empty" aria-label="Workspace" />
    </main>
  );
}

createRoot(document.getElementById("root")).render(<App />);
