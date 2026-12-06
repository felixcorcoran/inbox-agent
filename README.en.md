# inbox-agent

[Leer en español](README.md)

An AI front desk for small businesses. Customers write from a chat widget on the business's website; an agent answers right away using the business's own facts (services, prices, opening hours, free slots, notes) and books the appointment once the customer picks a free time. **A reply with anything that does not come from those facts is not sent: it waits for a person.** A business that prefers to can review every reply before it goes out.

**[Try it without signing up →](https://inbox-agent-rust.vercel.app/en/demo)** It creates a sandbox salon just for you, with the customer's chat next to the inbox, deleted the next day. The interface is in English and Spanish; the sample salon's data is in Spanish, and the assistant replies in the customer's language.

![The demo with the customer's chat beside it. Lucy asks, in English, about the price of a haircut, a slot on Tuesday afternoon and parking. The assistant answers at once with the price, the car park and a free slot at 17:00, booking nothing. When Lucy says it works for her, it books it and confirms, in English. Nothing is left pending in the inbox.](docs/capturas/demo-bandeja-y-chat-en.png)

When a business reviews replies before they go out, the inbox shows the assistant's draft, with the booking it will make, the note it quotes and the steps it took. Both screenshots come from the public demo, with the real Gemini model:

![The assistant's draft in English, though the business's data is in Spanish, after Lucy picked 17:00: the booking with Javi on Tuesday at 17:00 that approving will make, the note it quotes and the steps it took.](docs/capturas/borrador-en.png)

The design document and the 19 architecture decision records are written in Spanish: [design](docs/diseno.md), [decisions](docs/decisiones/README.md). The code, its comments and the commit messages are in English. How to run it locally is in the [Spanish README](README.md#en-local).

## How it is built

I build it with [Claude Code](https://claude.com/claude-code) as an assistant. The decisions are mine: what to build, the design and every architecture decision (each one reasoned in [`docs/decisiones/`](docs/decisiones/README.md), in Spanish). I also review every change before it goes in. AI helps me write faster; tests against a real database and CI check that the code does what it claims.

## Constraints that shape everything

1. **It costs almost nothing to run.** Everything runs on free tiers with no credit card. The one exception is the public demo's Gemini key: it is paid, so the demo does not depend on the free tier's per-minute limit, and the app caps it at 300 assistant replies a day in total, so the most it can spend is bounded. If a quota runs out, the feature degrades with a clear message.
2. **Anyone can try it in 30 seconds** without signing up: `/demo` opens a sandbox business with the customer chat and the owner inbox side by side.
3. **The assistant answers on its own; the limits are in code.** Tools the model can call have no side effects. Sending and booking go through the same step a person would use, which checks the slot again, and the database rules out overlapping appointments. A reply with facts that do not come from the business, or a second booking in the same conversation, waits for a person.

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
