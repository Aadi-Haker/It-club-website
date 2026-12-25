import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { SiteFooter } from "../components/site-footer";

describe("SiteFooter", () => {
  it("renders the requested navigation, contact details, and validated signup form", () => {
    const footer = renderToStaticMarkup(createElement(SiteFooter));

    expect(footer).toContain("Fostering a culture of innovation and excellence in computer science at CCRC.");
    expect(footer).toContain('href="mailto:itclub@ccrc.edu.np"');
    expect(footer).toContain("Join our Discord");
    expect(footer).toContain("CCRC, Balkumari, Lalitpur, Nepal");
    expect(footer).toContain('placeholder="Enter your email"');
    expect(footer).toContain('type="email"');
    expect(footer).toContain("Subscribe to Updates");
    expect(footer.match(/class="club-footer-heading"/g)).toHaveLength(3);
  });
});