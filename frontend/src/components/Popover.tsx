import { useEffect, useId, useRef, useState, type ReactNode } from "react";

/**
 * Glass popover anchored flush to its trigger. Opens on hover (with a short intent delay),
 * on click and on keyboard focus + Enter; closes on Escape, outside click or pointer leave.
 */
export function Popover({
  trigger,
  children,
  align = "left",
  placement = "below",
  width = 360,
  className = "",
}: {
  trigger: (props: { "aria-expanded": boolean; "aria-controls": string; onClick: () => void }) => ReactNode;
  children: ReactNode;
  align?: "left" | "right" | "stretch";
  placement?: "below" | "above" | "right";
  width?: number | "trigger";
  className?: string;
}) {
  const [open, setOpen] = useState(false);
  const id = useId();
  const root = useRef<HTMLDivElement>(null);
  const timer = useRef<number | undefined>(undefined);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    const onDown = (e: PointerEvent) => {
      if (root.current && !root.current.contains(e.target as Node)) setOpen(false);
    };
    window.addEventListener("keydown", onKey);
    window.addEventListener("pointerdown", onDown);
    return () => {
      window.removeEventListener("keydown", onKey);
      window.removeEventListener("pointerdown", onDown);
    };
  }, [open]);

  useEffect(() => () => window.clearTimeout(timer.current), []);

  const later = (value: boolean, ms: number) => {
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => setOpen(value), ms);
  };

  const pos =
    placement === "above"
      ? "bottom-full mb-1"
      : placement === "right"
        ? "left-full top-0 ml-1"
        : "top-full mt-1";
  const side =
    placement === "right"
      ? ""
      : align === "right"
        ? "right-0"
        : align === "stretch"
          ? "left-0 right-0"
          : "left-0";

  return (
    <div
      ref={root}
      className={`relative ${className}`}
      onPointerEnter={(e) => e.pointerType === "mouse" && later(true, 120)}
      onPointerLeave={(e) => e.pointerType === "mouse" && later(false, 160)}
    >
      {trigger({
        "aria-expanded": open,
        "aria-controls": id,
        onClick: () => {
          window.clearTimeout(timer.current);
          setOpen((o) => !o);
        },
      })}
      {open && (
        <div
          id={id}
          role="dialog"
          className={`glass-2 pop-in absolute z-50 ${pos} ${side} p-3 text-xs text-ink-soft`}
          style={{
            width: width === "trigger" || align === "stretch" ? undefined : width,
            maxWidth: "calc(100vw - 20px)",
          }}
        >
          {children}
        </div>
      )}
    </div>
  );
}
