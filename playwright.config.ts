import { defineConfig, devices } from "@playwright/test";

// Runs the real stack: Next.js (production build) in front of FastAPI with
// uvicorn, both against DATABASE_URL. Emails are printed, not sent, email
// verification is off so a test can sign up and go straight in, and so is the
// sign-in rate limit, since every test signs up from the same address.
const env = {
  DATABASE_URL: process.env.DATABASE_URL ?? "",
  BETTER_AUTH_URL: "http://localhost:3000",
  BETTER_AUTH_SECRET: "e2e-only-secret-that-is-long-enough-to-pass",
  AUTH_REQUIRE_EMAIL_VERIFICATION: "false",
  AUTH_RATE_LIMIT: "false",
  // Every test writes from the same address; the limits have their own tests.
  WIDGET_THREADS_PER_IP_PER_HOUR: "10000",
  // A scripted model (backend/inbox_api/agent/fake.py), not Gemini.
  LLM_FAKE: "true",
  INBOX_API_ORIGIN: "http://127.0.0.1:8000",
};

export default defineConfig({
  testDir: "e2e",
  fullyParallel: true,
  forbidOnly: Boolean(process.env.CI),
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? "github" : "list",
  use: {
    baseURL: "http://localhost:3000",
    trace: "off",
    locale: "es-ES",
  },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"] } },
    { name: "phone", use: { ...devices["Pixel 7"] } },
  ],
  webServer: [
    {
      command: "uv run uvicorn api.index:app --port 8000",
      url: "http://127.0.0.1:8000/api/v1/healthz",
      env,
      reuseExistingServer: !process.env.CI,
    },
    {
      command: "npm run build && npm run start",
      url: "http://localhost:3000",
      env,
      timeout: 240_000,
      reuseExistingServer: !process.env.CI,
    },
  ],
});
