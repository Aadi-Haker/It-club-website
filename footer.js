(() => {
  if (document.querySelector(".club-footer")) return;

  const scriptUrl = document.currentScript?.src;
  if (scriptUrl && !document.querySelector('link[data-club-footer-styles]')) {
    const stylesheet = document.createElement("link");
    stylesheet.rel = "stylesheet";
    stylesheet.href = new URL("footer.css", scriptUrl).href;
    stylesheet.dataset.clubFooterStyles = "true";
    document.head.append(stylesheet);
  }

  const footer = document.createElement("footer");
  footer.className = "club-footer";
  footer.setAttribute("aria-label", "Site footer");
  footer.innerHTML = `
    <div class="club-footer-grid">
      <section class="club-footer-brand" aria-label="IT Club">
        <a class="club-footer-logo" href="index.html" aria-label="IT Club home">
          <img src="assets/logo.png" alt="IT Club logo" width="112" height="88">
        </a>
        <p class="club-footer-est">EST. 2011</p>
        <p class="club-footer-description">Fostering a culture of innovation and excellence in computer science at CCRC. Join us to transform ideas into reality.</p>
        <div class="club-footer-socials" aria-label="Social media">
          <button class="club-footer-social" type="button" aria-label="Facebook club link not provided" title="Facebook club link not provided" disabled>
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M14 8h3V4h-3c-3.3 0-5 2-5 5v2H6v4h3v5h4v-5h3l1-4h-4V9c0-.7.3-1 1-1Z"/></svg>
          </button>
          <button class="club-footer-social" type="button" aria-label="Instagram club link not provided" title="Instagram club link not provided" disabled>
            <svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><circle cx="18" cy="6" r="1" class="club-footer-icon-fill"/></svg>
          </button>
          <button class="club-footer-social" type="button" aria-label="Discord club link not provided" title="Discord club link not provided" disabled>
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M19.5 5.5a17 17 0 0 0-4.2-1.3l-.5 1a15 15 0 0 0-5.6 0l-.5-1a17 17 0 0 0-4.2 1.3C1.8 9.4 1 13.2 1.4 17a17 17 0 0 0 5.1 2.6l1.1-1.8-1.7-.8.4-.3a12 12 0 0 0 11.4 0l.4.3-1.7.8 1.1 1.8a17 17 0 0 0 5.1-2.6c.5-4.4-.8-8.1-3.1-11.5ZM8.8 14.7c-1 0-1.8-.9-1.8-2s.8-2 1.8-2 1.8.9 1.8 2-.8 2-1.8 2Zm6.4 0c-1 0-1.8-.9-1.8-2s.8-2 1.8-2 1.8.9 1.8 2-.8 2-1.8 2Z"/></svg>
          </button>
        </div>
      </section>

      <nav class="club-footer-column" aria-label="Footer navigation">
        <h2 class="club-footer-heading">Navigation</h2>
        <ul class="club-footer-links">
          <li><a href="index.html">Home</a></li>
          <li><a href="index.html#about">About Us</a></li>
          <li><a href="events.html">Events</a></li>
          <li><a href="team.html">Our Team</a></li>
          <li><a href="join.html">Join Club</a></li>
        </ul>
      </nav>

      <section class="club-footer-column" aria-labelledby="club-footer-contact-heading">
        <h2 class="club-footer-heading" id="club-footer-contact-heading">Get in touch</h2>
        <div class="club-footer-contact-list">
          <div class="club-footer-contact-row">
            <span class="club-footer-contact-icon club-footer-mail" aria-hidden="true"><svg viewBox="0 0 24 24"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="m4 7 8 6 8-6"/></svg></span>
            <div><span class="club-footer-label">Email address</span><a class="club-footer-contact-value" href="mailto:itclub@ccrc.edu.np">itclub@ccrc.edu.np</a></div>
          </div>
          <div class="club-footer-contact-row">
            <span class="club-footer-contact-icon club-footer-discord" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M19.5 5.5a17 17 0 0 0-4.2-1.3l-.5 1a15 15 0 0 0-5.6 0l-.5-1a17 17 0 0 0-4.2 1.3C1.8 9.4 1 13.2 1.4 17a17 17 0 0 0 5.1 2.6l1.1-1.8-1.7-.8.4-.3a12 12 0 0 0 11.4 0l.4.3-1.7.8 1.1 1.8a17 17 0 0 0 5.1-2.6c.5-4.4-.8-8.1-3.1-11.5ZM8.8 14.7c-1 0-1.8-.9-1.8-2s.8-2 1.8-2 1.8.9 1.8 2-.8 2-1.8 2Zm6.4 0c-1 0-1.8-.9-1.8-2s.8-2 1.8-2 1.8.9 1.8 2-.8 2-1.8 2Z"/></svg></span>
            <div><span class="club-footer-label">Discord community</span><a class="club-footer-contact-value" href="mailto:itclub@ccrc.edu.np?subject=Discord%20Community%20Invite" title="Email us to request a Discord invite">Join our Discord</a></div>
          </div>
          <div class="club-footer-contact-row">
            <span class="club-footer-contact-icon club-footer-location" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M20 10c0 5-8 12-8 12S4 15 4 10a8 8 0 1 1 16 0Z"/><circle cx="12" cy="10" r="2.5"/></svg></span>
            <div><span class="club-footer-label">Our location</span><span class="club-footer-contact-value">CCRC, Balkumari, Lalitpur, Nepal</span></div>
          </div>
        </div>
      </section>

      <section class="club-footer-column" aria-labelledby="club-footer-updates-heading">
        <h2 class="club-footer-heading" id="club-footer-updates-heading">Stay updated</h2>
        <p class="club-footer-description club-footer-updates-copy">Get notified about upcoming events, workshops, and tech news from CCRC IT Club.</p>
        <form class="club-footer-form">
          <label class="club-footer-visually-hidden" for="club-footer-email">Email address</label>
          <input id="club-footer-email" name="email" type="email" autocomplete="email" placeholder="Enter your email" required>
          <button class="club-footer-submit" type="submit"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="m22 2-7 20-4-9-9-4 20-7ZM22 2 11 13"/></svg><span>Subscribe to Updates</span></button>
          <p class="club-footer-form-status" role="status" aria-live="polite"></p>
        </form>
      </section>
    </div>
  `;

  const previousFooter = document.querySelector("footer.footer");
  if (previousFooter) previousFooter.replaceWith(footer);
  else document.body.append(footer);

  const form = footer.querySelector(".club-footer-form");
  const email = footer.querySelector('input[type="email"]');
  const status = footer.querySelector(".club-footer-form-status");
  form?.addEventListener("submit", (event) => {
    event.preventDefault();
    if (!email?.checkValidity()) {
      email?.reportValidity();
      return;
    }
    if (status) status.textContent = "Newsletter delivery is not connected yet. Email us to subscribe.";
  });
})();