# Local V3 demo

Start Docker Desktop/Engine, then run `npm run dev` from this V3 folder. Initial installation and migrations are described in README.md; startup does not install dependencies or change your schema. Ctrl+C stops both native servers; `npm run services:stop` optionally stops the containers without removing data.

Open http://localhost:3000 and sign in:

- Email: `demo@home-expense.local`
- Password: `HomeDemo!2026`

This is a synthetic local review account, not a production credential. It was seeded with 18 months of expenses, salary records, absences, advances and paid/unpaid obligations. The seed command refuses to overwrite an existing demo. Dates are relative to the date of seeding; no automatic month rollover runs.

Try Dashboard category/role drilldowns, Household Help staff details and salary history, and Reports year/month/category selections. Sunita has mixed deductible absences and advances; Rahul demonstrates remaining salary clamped to zero. Expense edits replace monthly amounts while original payment obligations retain their original amount. Paying a bill does not remove its cost from reports.

Changes to the demo are real PostgreSQL writes. There is no automatic reset. Use a new signup account to review empty states and isolation without changing the demo.

The assistant requires a private backend `OPENAI_API_KEY` in the root V3 `.env`, then a backend restart. Never paste the key into chat, `.env.example`, frontend source or `NEXT_PUBLIC_*` variables. Without a key, other features work and chat explains the missing configuration. Automated tests do not call OpenAI.

Password recovery delivers to the local Mailpit inbox at http://localhost:8025. That development inbox is shared on this machine and must never be publicly exposed. It contains usable reset links; do not share screenshots or commit its contents.
