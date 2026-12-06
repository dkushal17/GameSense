import type { NextConfig } from "next";

// Deployed backend (ADR 0014). Vercel sets VERCEL=1 while it builds; there, the site
// talks to the Render API unless NEXT_PUBLIC_API_URL says otherwise. Local builds and
// the e2e tests are unaffected and keep http://localhost:8000.
const DEPLOYED_API_URL = "https://gamesense-api-59it.onrender.com";

const nextConfig: NextConfig = {
  env:
    process.env.VERCEL && !process.env.NEXT_PUBLIC_API_URL
      ? { NEXT_PUBLIC_API_URL: DEPLOYED_API_URL }
      : {},
};

export default nextConfig;
