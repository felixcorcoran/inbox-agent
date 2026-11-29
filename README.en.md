# inbox-agent (working name)

[Leer en español](README.md)

An AI front desk for small businesses. Customers write from a chat widget on the business's website; an agent drafts the reply using the business's own facts (services, prices, opening hours, availability, FAQ) and proposes actions such as a booking. **Nothing reaches the customer, and nothing is booked, until a person approves it.**

Status: skeleton (milestone M0). Next.js and FastAPI run together and the API checks the database; no product features yet. See the Spanish README for how to run it locally.

The design document and the architecture decision records are written in Spanish: [design](docs/diseno.md), [decisions](docs/decisiones/README.md). The code, its comments and the commit messages are in English.

## Constraints that shape everything

1. **It costs nothing to run.** Free tiers only, no credit card on any provider (so no provider can bill it). If a quota runs out, the feature degrades with a clear message; it never bills.
2. **Anyone can try it in 30 seconds** without signing up: `/demo` opens a sandbox business with the customer chat and the owner inbox side by side.
3. **The agent proposes, people decide.** Tools the model can call have no side effects; approval executes them.

## Stack

| Layer | Choice |
|---|---|
| Web | Next.js (App Router), React, TypeScript, TanStack Query, Tailwind CSS |
| API and agent | Python, FastAPI, Pydantic v2, SQLAlchemy Core, Alembic |
| Data | PostgreSQL on Neon with pgvector, row-level security |
| AI | Gemini (free tier) behind a provider port; Claude/OpenAI adapters possible |
| Auth | Better Auth in Next.js, JWTs verified by FastAPI through JWKS |
| Email / billing | Resend (free) / Stripe in test mode |
| Hosting / CI | One Vercel Hobby project / GitHub Actions |
