import type { NextConfig } from "next";
import createNextIntlPlugin from "next-intl/plugin";

const API_INTERNAL_URL = process.env.API_INTERNAL_URL ?? "http://127.0.0.1:8000";

const nextConfig: NextConfig = {
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
  // Locally, /api is passed to the API so the site and API share one origin, as Caddy does in production.
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${API_INTERNAL_URL}/api/:path*` }];
  },
  poweredByHeader: false,
  // A self-contained server for the Docker image (apps/web/Dockerfile).
  output: "standalone",
};

const withNextIntl = createNextIntlPlugin();
export default withNextIntl(nextConfig);
