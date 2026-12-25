"use client";

import { useState, type FormEvent } from "react";
import Image from "next/image";
import { legacyUrl } from "../lib/legacy-url";

export function SiteFooter() {
  const [message, setMessage] = useState("");

  function handleSubscribe(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    if (!form.reportValidity()) return;
    setMessage("Newsletter delivery is not connected yet. Email us to subscribe.");
  }

  return (
    <footer aria-label="Site footer" className="club-footer">
      <div className="club-footer-grid">
        <section aria-label="IT Club" className="club-footer-brand">
          <a aria-label="IT Club home" className="club-footer-logo" href={legacyUrl("/")}>
            <Image alt="IT Club logo" height={88} src={legacyUrl("/assets/logo.png")} unoptimized width={112} />
          </a>
          <p className="club-footer-est">EST. 2011</p>
          <p className="club-footer-description">Fostering a culture of innovation and excellence in computer science at CCRC. Join us to transform ideas into reality.</p>
          <div aria-label="Social media" className="club-footer-socials">
            <button aria-label="Facebook club link not provided" className="club-footer-social" disabled title="Facebook club link not provided" type="button">
              <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M14 8h3V4h-3c-3.3 0-5 2-5 5v2H6v4h3v5h4v-5h3l1-4h-4V9c0-.7.3-1 1-1Z" /></svg>
            </button>
            <button aria-label="Instagram club link not provided" className="club-footer-social" disabled title="Instagram club link not provided" type="button">
              <svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="5" /><circle cx="12" cy="12" r="4" /><circle className="club-footer-icon-fill" cx="18" cy="6" r="1" /></svg>
            </button>
            <button aria-label="Discord club link not provided" className="club-footer-social" disabled title="Discord club link not provided" type="button">
              <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M19.5 5.5a17 17 0 0 0-4.2-1.3l-.5 1a15 15 0 0 0-5.6 0l-.5-1a17 17 0 0 0-4.2 1.3C1.8 9.4 1 13.2 1.4 17a17 17 0 0 0 5.1 2.6l1.1-1.8-1.7-.8.4-.3a12 12 0 0 0 11.4 0l.4.3-1.7.8 1.1 1.8a17 17 0 0 0 5.1-2.6c.5-4.4-.8-8.1-3.1-11.5ZM8.8 14.7c-1 0-1.8-.9-1.8-2s.8-2 1.8-2 1.8.9 1.8 2-.8 2-1.8 2Zm6.4 0c-1 0-1.8-.9-1.8-2s.8-2 1.8-2 1.8.9 1.8 2-.8 2-1.8 2Z" /></svg>
            </button>
          </div>
        </section>

        <nav aria-label="Footer navigation" className="club-footer-column">
          <h2 className="club-footer-heading">Navigation</h2>
          <ul className="club-footer-links">
            <li><a href={legacyUrl("/")}>Home</a></li>
            <li><a href={legacyUrl("/index.html#about")}>About Us</a></li>
            <li><a href={legacyUrl("/events.html")}>Events</a></li>
            <li><a href={legacyUrl("/team.html")}>Our Team</a></li>
            <li><a href={legacyUrl("/join.html")}>Join Club</a></li>
          </ul>
        </nav>

        <section aria-labelledby="club-footer-contact-heading" className="club-footer-column">
          <h2 className="club-footer-heading" id="club-footer-contact-heading">Get in touch</h2>
          <div className="club-footer-contact-list">
            <div className="club-footer-contact-row">
              <span aria-hidden="true" className="club-footer-contact-icon club-footer-mail"><svg viewBox="0 0 24 24"><rect x="3" y="5" width="18" height="14" rx="2" /><path d="m4 7 8 6 8-6" /></svg></span>
              <div><span className="club-footer-label">Email address</span><a className="club-footer-contact-value" href="mailto:itclub@ccrc.edu.np">itclub@ccrc.edu.np</a></div>
            </div>
            <div className="club-footer-contact-row">
              <span aria-hidden="true" className="club-footer-contact-icon club-footer-discord"><svg viewBox="0 0 24 24"><path d="M19.5 5.5a17 17 0 0 0-4.2-1.3l-.5 1a15 15 0 0 0-5.6 0l-.5-1a17 17 0 0 0-4.2 1.3C1.8 9.4 1 13.2 1.4 17a17 17 0 0 0 5.1 2.6l1.1-1.8-1.7-.8.4-.3a12 12 0 0 0 11.4 0l.4.3-1.7.8 1.1 1.8a17 17 0 0 0 5.1-2.6c.5-4.4-.8-8.1-3.1-11.5ZM8.8 14.7c-1 0-1.8-.9-1.8-2s.8-2 1.8-2 1.8.9 1.8 2-.8 2-1.8 2Zm6.4 0c-1 0-1.8-.9-1.8-2s.8-2 1.8-2 1.8.9 1.8 2-.8 2-1.8 2Z" /></svg></span>
              <div><span className="club-footer-label">Discord community</span><a className="club-footer-contact-value" href="mailto:itclub@ccrc.edu.np?subject=Discord%20Community%20Invite" title="Email us to request a Discord invite">Join our Discord</a></div>
            </div>
            <div className="club-footer-contact-row">
              <span aria-hidden="true" className="club-footer-contact-icon club-footer-location"><svg viewBox="0 0 24 24"><path d="M20 10c0 5-8 12-8 12S4 15 4 10a8 8 0 1 1 16 0Z" /><circle cx="12" cy="10" r="2.5" /></svg></span>
              <div><span className="club-footer-label">Our location</span><span className="club-footer-contact-value">CCRC, Balkumari, Lalitpur, Nepal</span></div>
            </div>
          </div>
        </section>

        <section aria-labelledby="club-footer-updates-heading" className="club-footer-column">
          <h2 className="club-footer-heading" id="club-footer-updates-heading">Stay updated</h2>
          <p className="club-footer-description club-footer-updates-copy">Get notified about upcoming events, workshops, and tech news from CCRC IT Club.</p>
          <form className="club-footer-form" onSubmit={handleSubscribe}>
            <label className="club-footer-visually-hidden" htmlFor="club-footer-email">Email address</label>
            <input autoComplete="email" id="club-footer-email" name="email" placeholder="Enter your email" required type="email" />
            <button className="club-footer-submit" type="submit"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="m22 2-7 20-4-9-9-4 20-7ZM22 2 11 13" /></svg><span>Subscribe to Updates</span></button>
            <p className="club-footer-form-status" role="status" aria-live="polite">{message}</p>
          </form>
        </section>
      </div>
    </footer>
  );
}