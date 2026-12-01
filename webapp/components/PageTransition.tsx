"use client";

import { usePathname } from "next/navigation";

export function PageTransition({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const reserveGlobalNav = pathname !== "/";
  return (
    <div
      className={`page-enter h-full overflow-hidden ${reserveGlobalNav ? "pt-14 sm:pt-16" : ""}`}
    >
      {children}
    </div>
  );
}
