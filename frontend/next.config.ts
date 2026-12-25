import type { NextConfig } from "next";
import { isValidProductionOrigin } from "./lib/production-origin";

const publicUrlVariables = [
  "NEXT_PUBLIC_SITE_URL",
  "NEXT_PUBLIC_API_BASE_URL",
  "NEXT_PUBLIC_LEGACY_SITE_URL",
] as const;

if (process.env.NODE_ENV === "production") {
  const invalidVariables = publicUrlVariables.filter((name) => {
    return !isValidProductionOrigin(process.env[name]);
  });

  if (invalidVariables.length > 0) {
    throw new Error(
      `Production requires public HTTPS origins without credentials, paths, query strings, or fragments for: ${invalidVariables.join(", ")}`,
    );
  }
}

const nextConfig: NextConfig = {
  poweredByHeader: false,
  productionBrowserSourceMaps: false,
  reactStrictMode: true,
  async headers() {
    const securityHeaders = [
      { key: "X-Content-Type-Options", value: "nosniff" },
      { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
      { key: "X-Frame-Options", value: "DENY" },
      { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
    ];

    if (process.env.NODE_ENV === "production") {
      securityHeaders.push({
        key: "Strict-Transport-Security",
        value: "max-age=31536000",
      });
    }

    return [{ source: "/:path*", headers: securityHeaders }];
  },
};

export default nextConfig;