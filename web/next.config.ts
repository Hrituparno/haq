import type { NextConfig } from "next";

// The API serves the exported site in production. In development,
// proxy /api to a separately running API (HAQ_API, default http://localhost:8000).
const dev = process.env.NODE_ENV === "development";
const config: NextConfig = dev
  ? { async rewrites() { return [{ source: "/api/:path*", destination: `${process.env.HAQ_API ?? "http://localhost:8000"}/api/:path*` }]; } }
  : { output: "export" };

export default config;
