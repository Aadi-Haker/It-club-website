"use client";

import { useState } from "react";
import Link from "next/link";
import { legacyUrl } from "@/lib/legacy-url";
import { ThemeToggle } from "@/components/theme-toggle";

const navigation = [
  ["Events", "/events.html"],
  ["Projects", "/projects.html"],
  ["Code Lab", "/code-lab"],
  ["Team", "/team.html"],
  ["Results", "/results.html"],
] as const;

export function SiteHeader() {
  const [menuOpen, setMenuOpen] = useState(false);

  return (
    <header className="site-header">
      <nav aria-label="Main navigation" className="nav-shell">
        <Link aria-label="IT Club home" className="brand" href="/">
          <span aria-hidden="true" className="brand-mark">
            IT
          </span>
          <span>IT club</span>
        </Link>

        <button
          aria-controls="primary-navigation"
          aria-expanded={menuOpen}
          aria-label={menuOpen ? "Close navigation menu" : "Open navigation menu"}
          className="mobile-toggle"
          onClick={() => setMenuOpen((open) => !open)}
          type="button"
        >
          <span aria-hidden="true">{menuOpen ? "×" : "☰"}</span>
        </button>

        <ul className={`nav-links${menuOpen ? " is-open" : ""}`} id="primary-navigation">
          {navigation.map(([label, path]) => (
            <li key={label}>
              {path === "/code-lab" ? (
                <Link href={path} onClick={() => setMenuOpen(false)}>{label}</Link>
              ) : (
                <a href={legacyUrl(path)} onClick={() => setMenuOpen(false)}>{label}</a>
              )}
            </li>
          ))}
        </ul>

        <div className="nav-actions">
          <ThemeToggle />
          <a className="button button-primary button-small" href={legacyUrl("/join.html")}>
            Become a member
          </a>
        </div>
      </nav>
    </header>
  );
}