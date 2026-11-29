import type { NextConfig } from "next";

// The API is FastAPI (backend/), not Next.js. In development it runs on its
// own port with uvicorn; on Vercel it is the Python function in api/index.py.
// Either way the browser calls /api/v1/* on this same origin.
const apiTarget =
  process.env.NODE_ENV === "development"
    ? "http://127.0.0.1:8000/api/v1/:path*"
    : "/api/";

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
  rewrites() {
    return [{ source: "/api/v1/:path*", destination: apiTarget }];
  },
};

export default nextConfig;
