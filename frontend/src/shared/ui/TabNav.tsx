"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef } from "react";

import { cn } from "@/shared/lib/cn";

export interface TabItem {
  href: string;
  label: string;
}

/** Route tabs; the active tab is the one whose href matches the current path. */
export function TabNav({ items }: { items: TabItem[] }) {
  const pathname = usePathname();
  const nav = useRef<HTMLElement>(null);
  // On a narrow screen the tabs scroll sideways: keep the active one in view.
  useEffect(() => {
    const el = nav.current;
    const active = el?.querySelector<HTMLElement>("[aria-current=page]");
    if (!el || !active) return;
    const left = active.offsetLeft;
    if (left < el.scrollLeft) el.scrollLeft = left;
    else if (left + active.offsetWidth > el.scrollLeft + el.clientWidth) el.scrollLeft = left + active.offsetWidth - el.clientWidth;
  }, [pathname]);
  return (
    <nav ref={nav} aria-label="Match sections" className="relative flex gap-0.5 overflow-x-auto [scrollbar-width:none] sm:gap-2">
      {items.map((item) => {
        const active = pathname === item.href;
        return (
          <Link
            key={item.href}
            href={item.href}
            aria-current={active ? "page" : undefined}
            className={cn(
              "relative shrink-0 border-b-2 px-2.5 py-2.5 text-center text-[13px] font-semibold transition-colors sm:px-4 sm:text-sm",
              "focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-brand",
              active ? "border-brand text-brand" : "border-transparent text-muted hover:bg-surface-2 hover:text-text",
            )}
          >
            {item.label}
          </Link>
        );
      })}
    </nav>
  );
}
