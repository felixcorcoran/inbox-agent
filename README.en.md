# inbox-agent (working name)

[Leer en español](README.md)

An AI front desk for small businesses. Customers write from a chat widget on the business's website; an agent drafts the reply using the business's own facts (services, prices, opening hours, availability, FAQ) and proposes actions such as a booking. **Nothing reaches the customer, and nothing is booked, until a person approves it.**

Status: milestones M0 to M4 done: accounts and teams, services and availability, the website chat with its inbox, and the assistant that drafts replies and proposes bookings for a person to approve. The public demo works: anyone can try it from the home page without signing up. See the Spanish README for how to run it locally.

The design document and the architecture decision records are written in Spanish: [design](docs/diseno.md), [decisions](docs/decisiones/README.md). The code, its comments and the commit messages are in English.

## How it is built

I build it with [Claude Code](https://claude.com/claude-code) as an assistant. The decisions are mine: what to build, the design and every architecture decision (each one reasoned in [`docs/decisiones/`](docs/decisiones/README.md), in Spanish). I also review every change before it goes in. AI helps me write faster; tests against a real database and CI check that the code does what it claims.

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
