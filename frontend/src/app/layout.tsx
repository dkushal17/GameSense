import type { Metadata, Viewport } from "next";
import Link from "next/link";

import { themeInitScript } from "@/shared/lib/theme";
import { ThemeToggle } from "@/shared/ui/ThemeToggle";

import "./globals.css";

export const metadata: Metadata = {
  title: "GameSense",
  description: "Cricket match replay, scorecards and analysis",
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#F5FAF8" },
    { media: "(prefers-color-scheme: dark)", color: "#0F1413" },
  ],
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeInitScript }} />
      </head>
      <body className="font-sans">
        <header className="border-b border-line bg-surface">
          <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-4 px-4 sm:px-6">
            <Link href="/" className="flex items-center gap-2 rounded-md focus-visible:ring-2 focus-visible:ring-brand focus-visible:outline-none">
              <span aria-hidden className="flex size-8 items-center justify-center rounded-md bg-brand font-display text-base font-bold text-on-brand">
                GS
              </span>
              <span className="font-display text-[22px] leading-7 font-semibold">GameSense</span>
            </Link>
            <ThemeToggle />
          </div>
        </header>
        {children}
      </body>
    </html>
  );
}
