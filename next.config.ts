import type { NextConfig } from "next";

// The API is FastAPI (backend/), not Next.js. On Vercel it is the Python
// function in api/index.py; elsewhere (development, end-to-end tests) it runs
// with uvicorn at INBOX_API_ORIGIN. Either way the browser calls /api/v1/* on
// this same origin.
const apiOrigin =
  process.env.INBOX_API_ORIGIN ??
  (process.env.NODE_ENV === "development" ? "http://127.0.0.1:8000" : null);
const apiTarget = apiOrigin ? `${apiOrigin}/api/v1/:path*` : "/api/";

const nextConfig: NextConfig = {
  cacheComponents: true,
  partialPrefetching: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
  headers() {
    return [
      {
        source: "/:path*",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
          {
            key: "Permissions-Policy",
            value: "camera=(), microphone=(), geolocation=(), payment=()",
          },
        ],
      },
    ];
  },
  rewrites() {
    return [{ source: "/api/v1/:path*", destination: apiTarget }];
  },
};

export default nextConfig;
