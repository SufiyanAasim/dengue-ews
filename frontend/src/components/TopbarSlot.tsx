import { useEffect, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";

export const TOPBAR_SLOT_ID = "topbar-center-slot";

/** Lets a page place its own controls (for example a view switcher) in the top bar's centre. */
export function TopbarSlot({ children }: { children: ReactNode }) {
  const [target, setTarget] = useState<HTMLElement | null>(null);
  useEffect(() => {
    setTarget(document.getElementById(TOPBAR_SLOT_ID));
  }, []);
  return target ? createPortal(children, target) : null;
}
