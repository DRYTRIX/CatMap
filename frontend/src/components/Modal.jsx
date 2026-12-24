import { useEffect, useRef } from "react";
import { createPortal } from "react-dom";
import { useFocusTrap } from "../hooks/useFocusTrap";

// Shared stack of open modals. Nested modals (e.g. a ConfirmDialog rendered
// inside an already-open SightingSheet) mount two Modal instances at once, so
// we gate Escape on the topmost one and reference-count the body scroll lock —
// otherwise one Escape closes both, and the inner unmount restores the wrong
// overflow value.
const modalStack = [];
let scrollLockPrev = "";
let idSeq = 0;

function isTopmost(id) {
  return modalStack[modalStack.length - 1] === id;
}

/**
 * Accessible modal: backdrop, role=dialog, focus trap, Esc-to-close,
 * body scroll lock. Children render inside the panel.
 */
export default function Modal({ onClose, labelledBy, className = "sheet", children }) {
  const panelRef = useRef(null);
  const idRef = useRef(++idSeq);
  useFocusTrap(panelRef, true);

  useEffect(() => {
    const id = idRef.current;
    modalStack.push(id);
    if (modalStack.length === 1) {
      scrollLockPrev = document.body.style.overflow;
      document.body.style.overflow = "hidden";
    }

    function onKey(e) {
      // Only the topmost modal reacts to Escape, so a single press doesn't
      // cascade through every stacked modal.
      if (e.key === "Escape" && isTopmost(id)) onClose();
    }
    document.addEventListener("keydown", onKey);

    return () => {
      document.removeEventListener("keydown", onKey);
      const i = modalStack.indexOf(id);
      if (i !== -1) modalStack.splice(i, 1);
      if (modalStack.length === 0) {
        document.body.style.overflow = scrollLockPrev;
      }
    };
  }, [onClose]);

  useSwipeToDismiss(panelRef, onClose);

  // Rendered on <body>: a modal opened from inside another sheet would
  // otherwise be positioned relative to that sheet (its open animation's
  // transform makes it the containing block for position: fixed) and end up
  // off-screen when the sheet is scrolled.
  return createPortal(
    <div className="overlay" onMouseDown={onClose}>
      <div
        ref={panelRef}
        className={className}
        role="dialog"
        aria-modal="true"
        aria-labelledby={labelledBy}
        tabIndex={-1}
        onMouseDown={(e) => e.stopPropagation()}
      >
        {children}
      </div>
    </div>,
    document.body,
  );
}

// Bottom sheets look draggable (the handle), so let a downward swipe from the
// top strip close them, like native sheets. Only the top strip starts a drag,
// and only while the sheet is scrolled to the top, so scrolling content and
// the small maps inside sheets keep working.
const DRAG_ZONE_PX = 64;
const CLOSE_DISTANCE_PX = 110;
const FLICK_SPEED_PX_PER_MS = 0.5;

function useSwipeToDismiss(panelRef, onClose) {
  const onCloseRef = useRef(onClose);
  onCloseRef.current = onClose;

  useEffect(() => {
    const panel = panelRef.current;
    if (!panel) return undefined;
    let start = null;

    function reset(animate) {
      panel.style.transition = animate ? "transform 0.2s ease" : "";
      panel.style.transform = "";
    }

    function onStart(e) {
      if (e.touches.length !== 1 || panel.scrollTop > 0) return;
      const touch = e.touches[0];
      if (touch.clientY - panel.getBoundingClientRect().top > DRAG_ZONE_PX) return;
      start = { y: touch.clientY, t: e.timeStamp, dy: 0 };
    }

    function onMove(e) {
      if (!start) return;
      const dy = Math.max(0, e.touches[0].clientY - start.y);
      start.dy = dy;
      // We own this gesture: no page scroll / pull-to-refresh underneath.
      if (dy > 0 && e.cancelable) e.preventDefault();
      panel.style.transition = "none";
      panel.style.transform = dy ? `translateY(${dy}px)` : "";
    }

    function onEnd(e) {
      if (!start) return;
      const { dy, t } = start;
      start = null;
      const speed = dy / Math.max(1, e.timeStamp - t);
      if (dy > CLOSE_DISTANCE_PX || (dy > 40 && speed > FLICK_SPEED_PX_PER_MS)) {
        panel.style.transition = "transform 0.18s ease-in";
        panel.style.transform = "translateY(100%)";
        setTimeout(() => onCloseRef.current?.(), 170);
      } else {
        reset(true);
      }
    }

    panel.addEventListener("touchstart", onStart, { passive: true });
    panel.addEventListener("touchmove", onMove, { passive: false });
    panel.addEventListener("touchend", onEnd);
    panel.addEventListener("touchcancel", onEnd);
    return () => {
      panel.removeEventListener("touchstart", onStart);
      panel.removeEventListener("touchmove", onMove);
      panel.removeEventListener("touchend", onEnd);
      panel.removeEventListener("touchcancel", onEnd);
    };
  }, [panelRef]);
}
