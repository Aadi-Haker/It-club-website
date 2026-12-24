import type { Metadata } from "next";
import type { ReactNode } from "react";
import Link from "next/link";
import { SiteHeader } from "@/components/site-header";
import { Providers } from "@/app/providers";
import { legacyUrl } from "@/lib/legacy-url";
import "./globals.css";

const siteUrl = process.env.NEXT_PUBLIC_SITE_URL ?? "http://localhost:3000";

export const metadata: Metadata = {
  metadataBase: new URL(siteUrl),
  title: {
    default: "IT Club — Build what comes next",
    template: "%s | IT Club",
  },
  description: "Learn software development, explore new ideas, and build alongside the IT Club community.",
  applicationName: "IT Club",
  openGraph: {
    type: "website",
    title: "IT Club — Build what comes next",
    description: "A community for curious builders.",
    siteName: "IT Club",
  },
};

export default function RootLayout({ children }: Readonly<{ children: ReactNode }>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body>
        <a className="skip-link" href="#main-content">
          Skip to content
        </a>
        <Providers>
          <SiteHeader />
          {children}
          <footer className="site-footer">
            <div className="container footer-inner">
              <Link className="brand footer-brand" href="/">
                <span aria-hidden="true" className="brand-mark">IT</span>
                <span>IT club</span>
              </Link>
              <p>Learn together. Build together.</p>
              <a href={legacyUrl("/community.html")}>Community guidelines</a>
            </div>
          </footer>
        </Providers>
      </body>
    </html>
  );
}