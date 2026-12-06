import React, { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import "./style.css";

const MIN_HEADER = 58;
const MAX_HEADER = 240;
const STORAGE_KEY = "sifo-header-height-v2";

function getSavedHeight() {
  try {
    const value = Number(localStorage.getItem(STORAGE_KEY));
    return Number.isFinite(value) && value >= MIN_HEADER
      ? Math.min(MAX_HEADER, value)
      : 72;
  } catch {
    return 72;
  }
}

function App() {
  const [height, setHeight] = useState(getSavedHeight);
  const headerRef = useRef(null);
  const dragRef = useRef(null);

  useEffect(() => {
    document.documentElement.style.setProperty("--header-height", height + "px");
  }, [height]);

  const startResize = (event) => {
    if (event.button !== 0 || dragRef.current) return;
    event.preventDefault();

    const header = headerRef.current;
    if (!header) return;

    const startHeight = header.getBoundingClientRect().height;
    const startY = event.clientY;
    const pointerId = event.pointerId;
    dragRef.current = { pointerId, startY, startHeight };

    const onMove = (moveEvent) => {
      if (moveEvent.pointerId !== pointerId) return;
      moveEvent.preventDefault();
      const nextHeight = Math.max(
        MIN_HEADER,
        Math.min(MAX_HEADER, Math.round(startHeight + moveEvent.clientY - startY))
      );
      header.style.height = nextHeight + "px";
      header.style.setProperty("--live-header-height", nextHeight + "px");
    };

    const onEnd = (endEvent) => {
      if (endEvent.pointerId !== pointerId) return;
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("pointerup", onEnd);
      window.removeEventListener("pointercancel", onEnd);

      const finalHeight = Math.max(
        MIN_HEADER,
        Math.min(MAX_HEADER, Math.round(header.getBoundingClientRect().height))
      );
      dragRef.current = null;
      setHeight(finalHeight);
      try {
        localStorage.setItem(STORAGE_KEY, String(finalHeight));
      } catch {
        // Resizing remains available when browser storage is disabled.
      }
    };

    window.addEventListener("pointermove", onMove, { passive: false });
    window.addEventListener("pointerup", onEnd);
    window.addEventListener("pointercancel", onEnd);
  };

  const resizeWithKeyboard = (event) => {
    if (event.key !== "ArrowUp" && event.key !== "ArrowDown") return;
    event.preventDefault();
    const delta = event.key === "ArrowDown" ? 8 : -8;
    const next = Math.max(MIN_HEADER, Math.min(MAX_HEADER, height + delta));
    setHeight(next);
    if (headerRef.current) headerRef.current.style.height = next + "px";
    try {
      localStorage.setItem(STORAGE_KEY, String(next));
    } catch {
      // Keep the current-session setting even without storage.
    }
  };

  return (
    <main className="app-shell">
      <header className="topbar" ref={headerRef} style={{ height: height + "px" }}>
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
            <span>LOCAL AI CORE</span>
          </div>
        </div>

        <div
          className="topbar-resizer"
          role="separator"
          tabIndex={0}
          aria-label="Tarik untuk mengubah tinggi header. Gunakan tombol panah atas dan bawah."
          aria-orientation="horizontal"
          aria-valuemin={MIN_HEADER}
          aria-valuemax={MAX_HEADER}
          aria-valuenow={height}
          title="Tarik ke atas atau ke bawah untuk mengubah tinggi header"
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
