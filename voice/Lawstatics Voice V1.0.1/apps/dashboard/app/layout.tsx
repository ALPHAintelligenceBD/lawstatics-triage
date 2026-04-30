import "./globals.css";
import Link from "next/link";
import type { ReactNode } from "react";

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>
        <main>
          <header className="hero">
            <span className="badge">Lawstatics Voice V1.0.0</span>
            <h1>Voice Intake Control Surface</h1>
            <p>
              Compact internal dashboard for call review, transcript/event inspection, packet review,
              and tenant-level intake policy control.
            </p>
          </header>
          <nav className="topnav">
            <Link href="/">Call Queue</Link>
            <Link href="/config">Tenant Config</Link>
            <a href="/system-diagram.html">Architecture Diagram</a>
          </nav>
          {children}
        </main>
      </body>
    </html>
  );
}
