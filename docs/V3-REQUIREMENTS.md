# Home Expense Calculator V3 — Production-Grade Modernization + Advanced LangGraph AI Agent

You are a senior full-stack engineer, Python backend engineer, software architect, AI engineer, and QA engineer.

I want you to transform my existing Home Expense Calculator V2 into a modern, production-grade V3 application.

This is a substantial modernization and rebuild, not just a UI redesign.

## Two primary objectives

**Objective 1 — Modernize the existing application**

Rebuild the frontend, backend, database architecture, authentication, and infrastructure using professional engineering practices while preserving all existing functionality and business workflows.

**Objective 2 — Build an advanced agentic AI assistant**

Add a LangGraph-powered AI assistant that can understand household data, answer complex questions, perform multi-step reasoning, execute conditional workflows, and safely modify application records using natural language.

Both objectives are equally important. The AI assistant must be fully integrated with the real application, not a separate demonstration or prototype.

---

# PART 1 — Audit the existing application

Before implementing anything:

1. Inspect the entire repository.
2. Read the original business and feature specification.
3. Read `SPECIFICATION.md` and other implementation/audit documentation, if present.
4. Inspect the actual source code, database, authentication, APIs, business logic, and tests.
5. Identify all existing features, workflows, and business rules.
6. Identify security issues, architectural weaknesses, incomplete implementations, and known defects.

Create a feature-parity checklist mapping existing V2 functionality to V3.

Preserve all existing functionality unless a change is necessary to fix a documented defect or I explicitly approve changing the behavior.

Do not silently change financial business rules.

Investigate existing issues involving salary advances, historical salary calculations, payment obligations, and record deletion. Document ambiguities before changing behavior.

Do not overwrite the existing application, its SQLite database, or the production application at hxcal.com.

---

# PART 2 — Required technology stack

Use the following stack.

## Frontend

- Next.js with App Router
- React
- TypeScript with strict type checking
- Tailwind CSS
- shadcn/ui
- Recharts

The frontend handles the dashboard, navigation, forms, charts, reports, authentication interface, and AI chatbot interface.

Do not implement authoritative business logic in frontend components.

## Backend

Use **Python + FastAPI for the entire application backend**.

Required technologies:

- Python 3.12 or another compatible supported version
- FastAPI
- Pydantic v2
- SQLAlchemy 2.x
- Alembic for database migrations
- PostgreSQL driver
- Pytest
- Ruff

Use a maintainable architecture separating:

- API routes
- Request and response schemas
- Authentication and authorization
- Domain/business services
- Database models and repositories
- Financial calculations
- AI agent tools and workflows

All authoritative business operations, financial calculations, database modifications, and AI tool execution must happen in the Python backend.

Next.js should primarily handle the frontend and communicate securely with FastAPI.

## Database — PostgreSQL, NOT Supabase

Use standard PostgreSQL as the application database.

**Do not use Supabase for the database, authentication, storage, APIs, or any other application service.**

The application must be independent of Supabase.

Requirements:

- Normalized relational schema
- Proper primary and foreign keys
- Database constraints and indexes
- SQLAlchemy models
- Alembic migrations
- Transaction management
- User/household-level data isolation
- Secure database access
- Precise financial data types

Use PostgreSQL `NUMERIC` and Python `Decimal`, or another precise monetary representation.

Avoid floating-point arithmetic for authoritative financial calculations.

The database should run locally during development and be deployable to a standard managed PostgreSQL provider later.

Do not require a paid database provider just to develop and test the application.

## Authentication — Python backend

Implement authentication using FastAPI and well-maintained Python security libraries.

Do not use Supabase Auth.

Requirements:

- Secure signup
- Login
- Logout
- Password recovery
- Secure password hashing using Argon2id or an appropriate established algorithm
- Secure HTTP-only cookies and server-side session management
- CSRF protection where applicable
- Session expiration and revocation
- Authentication rate limiting
- Proper user authorization
- Account-level data isolation

Do not invent custom cryptographic algorithms or insecure authentication mechanisms.

Use established libraries and security practices.

Ensure the authentication system works correctly between the Next.js frontend and FastAPI backend.

## AI technology

Use:

- OpenAI API
- LangGraph for Python
- Structured tool calling
- Pydantic tool schemas
- Persistent workflow state
- Human-in-the-loop approval workflows

I have already configured my OpenAI API key in the existing project.

Inspect the existing environment-variable configuration and securely adapt it to the Python backend.

Use `OPENAI_API_KEY` and a configurable `OPENAI_MODEL`.

Never expose the API key to the frontend, logs, Git, or API responses.

## Testing

- Pytest for backend tests
- Vitest for frontend unit tests
- Playwright for end-to-end testing
- Ruff for Python linting
- TypeScript type checking
- GitHub Actions CI

## Deployment

Prepare for:

- Vercel for the Next.js frontend
- A suitable Python hosting provider for FastAPI
- An independently hosted PostgreSQL database

Do not deploy to production without my explicit permission.

Avoid architecture that depends on any specific hosting provider.

---

# PART 3 — Rebuild the database and business architecture

The current V2 application stores household information in large JSON documents inside SQLite.

Replace this with a normalized PostgreSQL architecture.

Design appropriate tables for:

- Users and households
- Expense categories and subcategories
- Monthly expenses
- Household staff
- Employment and salary history
- Attendance and absences
- Salary advances
- Salary calculations and payment records
- Utility and other payment obligations
- Payment history
- Alerts and notifications
- AI conversations
- LangGraph workflow checkpoints
- AI approvals
- AI action audit logs

Implement appropriate relationships, constraints, and indexes.

Important requirements:

1. Preserve historical financial accuracy.
2. Prevent duplicate financial operations.
3. Use database transactions.
4. Handle concurrent modifications safely.
5. Preserve historical staff identities and salary records.
6. Enforce financial rules in backend services.
7. Support safe migrations and rollback procedures.
8. Ensure every user can access only their own authorized household data.
9. Avoid unnecessary duplication of derived financial values.
10. Design reusable backend services for both regular API routes and AI tools.

The AI agent must use the same business services as the regular application.

Do not duplicate salary calculation logic inside the agent.

---

# PART 4 — Preserve existing functionality

Preserve the complete feature set from the original business specification.

This includes:

## Expense management

- Monthly expenses
- Expense categories and subcategories
- Adding, editing, and deleting expenses
- Monthly totals
- Category summaries
- Historical expenses

## Household staff management

- Staff profiles
- Monthly salary information
- Attendance and absences
- Deductible and non-deductible absences
- Salary advances
- Salary calculations
- Historical staff information

## Payments

- Utility payment obligations
- Staff salary obligations
- Paid and unpaid statuses
- Payment tracking
- Relevant alerts

## Dashboard and reports

- Monthly spending overview
- Historical reports
- Category breakdowns
- Interactive charts
- Spending trends
- Expense and absence alerts

## User experience

- Authentication
- User profile and avatar
- Responsive layouts
- Demo data where appropriate
- Empty states
- Loading states
- Error handling

Treat the original specification as the authoritative feature-parity reference.

Do not replace working functionality with placeholders.

---

# PART 5 — UI/UX modernization

Create a polished, responsive, professional interface.

Requirements:

- Consistent design system
- Reusable components
- Clear navigation
- Modern dashboard
- Accessible forms and controls
- Responsive desktop and mobile layouts
- Interactive charts
- Good empty states
- Clear validation feedback
- Loading and error states
- Intuitive staff and expense workflows

Use shadcn/ui where appropriate.

Preserve the usability of the original application while improving its appearance and maintainability.

Avoid unnecessary animations and overengineering.

---

# PART 6 — Advanced LangGraph AI assistant

This is a major new feature.

Build an AI assistant integrated into the application that allows authenticated users to interact with their actual household data through natural language.

The assistant must support:

- Data retrieval
- Financial analysis
- Historical comparisons
- Attendance analysis
- Salary calculations
- Natural-language database modifications
- Multi-step workflows
- Conditional operations
- Conversational context
- Human approval before modifications

This must be a genuinely agentic system, not just a basic chatbot.

## 6.1 — Natural-language data retrieval

Examples:

- "How much did I spend this month?"
- "Who was absent more than three times in October?"
- "How much salary do I owe Sunita?"
- "Which bills are unpaid?"
- "How much did I spend on groceries over the last six months?"
- "Compare my electricity expenses for September and October."
- "Which expense category increased the most?"
- "How much have I spent on household staff this year?"

The agent must retrieve real records from the authenticated user's household.

Use deterministic backend calculations for financial results.

Never fabricate financial information.

## 6.2 — Natural-language modifications

Examples:

- "Mark Sunita absent yesterday and deduct her salary."
- "Add ₹2,000 to groceries this month."
- "Record a ₹500 advance for Rahul."
- "Update my electricity expense to ₹3,500."
- "Mark my October internet bill as paid."
- "Remove yesterday's absence for Sunita."

The agent should:

1. Interpret the request.
2. Identify the relevant records.
3. Resolve dates and references.
4. Validate the operation.
5. Prepare a change preview.
6. Request explicit confirmation.
7. Execute the approved operation.
8. Verify the database result.
9. Report the outcome.

Never allow the model to execute arbitrary SQL.

## 6.3 — Complex multi-step workflows

The assistant must support complex requests involving multiple dependent operations.

### Example A — Staff attendance and salary

"Find everyone who was absent more than twice this month, calculate their salary deductions, and tell me how much I owe each person."

The agent should:

- Retrieve staff records.
- Retrieve attendance.
- Identify employees matching the condition.
- Apply the established salary rules.
- Calculate amounts through backend services.
- Present an accurate summary.

### Example B — Multiple modifications

"Add ₹2,000 to groceries, mark Rahul absent today with salary deduction, and record a ₹500 advance for Sunita."

The agent should:

- Identify all three actions.
- Retrieve relevant records.
- Validate the operations.
- Prepare a complete change set.
- Request user approval.
- Execute the approved actions safely.
- Verify the results.
- Report successes or failures.

### Example C — Conditional operation

"If my electricity bill for October is unpaid, mark it as paid."

The agent should:

- Retrieve the relevant obligation.
- Check its current status.
- Avoid unnecessary modifications if already paid.
- Request approval if a change is needed.
- Execute only after approval.

### Example D — Financial investigation

"Why did my household spending increase so much over the last three months?"

The agent should:

- Retrieve historical expenses.
- Compare monthly totals.
- Identify categories driving the increase.
- Explain findings with actual numbers.

Design flexible tools and workflows that support combinations of authorized operations.

Do not hardcode these example prompts.

## 6.4 — LangGraph architecture

Use LangGraph Python for agent orchestration.

Implement:

- Tool selection
- Multi-step execution
- Conditional branching
- Persistent workflow checkpoints
- Conversation context
- Human-in-the-loop interrupts and approvals
- Safe workflow resumption
- Error recovery
- Bounded tool execution
- Clear final responses

Keep the architecture maintainable.

Do not create unnecessary nodes or artificial complexity.

The LangGraph agent must use existing Python backend services.

## 6.5 — AI tools

Design structured tools for relevant operations.

Read tools may include:

- Get expenses
- Summarize expenses
- Compare spending periods
- Get staff members
- Get attendance
- Calculate salary
- Get salary advances
- Get unpaid obligations
- Get payment history

Write tools may include:

- Create or update expenses
- Record or remove absences
- Add salary advances
- Update staff records
- Mark obligations paid
- Correct existing records

Use Pydantic schemas and strict authorization.

Never let the model choose an arbitrary user ID or household ID to bypass access restrictions.

## 6.6 — Human approval for modifications

All AI-initiated persistent database modifications must require explicit user approval.

Before execution, display:

- Affected records
- Proposed changes
- Dates
- Financial amounts
- Salary or payment consequences
- Relevant warnings

Allow approval or cancellation.

Bind approvals to the exact proposed action set and authenticated user.

Revalidate authorization and record state before execution.

Use idempotency controls and database transactions where appropriate.

Prevent duplicate execution after retries or workflow resumption.

Clearly report partial failures when atomic execution is not possible.

## 6.7 — Conversational memory

Support contextual follow-up questions.

Example:

User: "How much did I spend on groceries this month?"

User: "What about last month?"

User: "Which month was higher?"

The assistant should understand the context.

Persist conversation history securely and scope it to the authenticated user.

Do not treat conversational memory as authoritative financial data.

## 6.8 — AI chatbot interface

Build a polished chat interface in Next.js.

Include:

- Chat history
- Streaming responses where practical
- Loading and execution states
- Structured financial summaries
- Approval cards
- Success/failure feedback
- Suggested example questions
- Responsive mobile layout

The interface should be understandable to ordinary users.

Do not expose internal chain-of-thought or sensitive backend information.

## 6.9 — AI security and reliability

Implement:

- Authentication on all agent endpoints
- User-scoped tool authorization
- Strict argument validation
- Prompt-injection defenses
- Protection against unauthorized data access
- Request timeouts
- Rate limits
- Token and cost controls
- Audit logs for AI modifications
- Persistent checkpoint security
- Duplicate-action prevention
- Clear error handling

Use targeted database queries rather than sending entire household datasets to the model.

Do not introduce RAG or a vector database unless there is a demonstrated need.

For financial calculations, use deterministic backend services instead of relying on LLM arithmetic.

---

# PART 7 — Production security and reliability

Address the known security limitations of V2.

Requirements:

- Secure authentication
- Strong user isolation
- Proper authorization
- Secure password recovery
- Removal of insecure development-only recovery mechanisms
- Input validation
- Secure CORS configuration
- CSRF protection where applicable
- Rate limiting
- Safe error handling
- Secrets management
- Transaction integrity
- Audit logging
- Appropriate logging and monitoring
- Database backup and recovery guidance
- Environment separation
- Secure file uploads

Do not expose credentials, private records, tokens, or stack traces in public responses.

Treat the application as handling real personal financial information.

---

# PART 8 — Testing and quality assurance

Implement comprehensive automated tests.

## Backend

Use Pytest to test:

- Authentication
- Authorization
- User data isolation
- Expense operations
- Salary calculations
- Absence deductions
- Salary advances
- Payment obligations
- Historical financial records
- Database constraints
- Transactions
- Concurrent modifications
- Error handling

## AI agent

Test:

- Tool selection
- Tool argument validation
- Multi-step workflows
- Conditional operations
- Financial calculations
- Ambiguous requests
- Approval and cancellation
- Workflow resumption
- Duplicate-write prevention
- Unauthorized tool calls
- Cross-user data isolation
- Model failures
- Tool failures

Use mocked LLM responses for deterministic tests.

Add controlled real-API integration checks where appropriate.

## Frontend

Test:

- Forms
- Navigation
- Authentication flows
- Expense management
- Staff management
- Chat interactions
- Approval dialogs

## End-to-end

Use Playwright for critical workflows.

Run linting, type checking, tests, and production builds.

Do not claim a feature works without appropriate verification.

---

# PART 9 — Data migration

Create a safe migration strategy from the existing V2 SQLite database to PostgreSQL.

Requirements:

- Preserve user data.
- Preserve historical financial records.
- Map existing entities to normalized tables.
- Validate migrated amounts.
- Detect inconsistencies.
- Produce a migration report.
- Provide rollback guidance.
- Avoid destructive changes.

Do not modify or delete the original SQLite database.

The existing hxcal.com application may also contain data in an older database.

Do not assume its schema matches V2 or attempt to modify production data.

Migration from that application should be planned separately after inspecting its actual schema and obtaining approval.

---

# PART 10 — Repository structure and developer experience

Organize the repository cleanly.

Suggested structure:

```text
home-expense-calculator/
├── frontend/
│   ├── src/
│   ├── app/
│   ├── components/
│   └── tests/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   ├── repositories/
│   │   ├── agents/
│   │   │   ├── graph/
│   │   │   ├── tools/
│   │   │   └── workflows/
│   │   └── main.py
│   ├── alembic/
│   └── tests/
├── docs/
├── .github/workflows/
└── README.md
```

Adjust if a different structure is better justified.

Provide:

- Clear setup instructions
- Environment-variable templates
- Dependency management
- Local development commands
- Database migration commands
- Test commands
- Deployment documentation
- Architecture documentation
- AI agent documentation

Make local development straightforward on Windows.

Use Docker Compose for local PostgreSQL and other necessary development services where appropriate.

Do not require Docker for every workflow if a simpler alternative is practical.

---

# PART 11 — Implementation phases

Work through these phases.

## Phase 1 — Audit and architecture

- Inspect the existing implementation.
- Review original specifications.
- Create the feature-parity checklist.
- Identify unresolved financial rules.
- Design the Next.js/FastAPI architecture.
- Design the PostgreSQL schema.
- Design the LangGraph workflows.
- Define tool contracts and approval mechanisms.
- Document migration risks.

## Phase 2 — Full-stack foundation

- Set up Next.js frontend.
- Set up FastAPI backend.
- Configure local PostgreSQL.
- Implement Python-managed authentication.
- Implement SQLAlchemy models and Alembic migrations.
- Establish API conventions and domain services.
- Configure testing and development environments.

## Phase 3 — Core application modernization

- Implement expense management.
- Implement staff management.
- Implement attendance.
- Implement salary calculations.
- Implement advances.
- Implement payment obligations.
- Implement reporting and dashboards.
- Rebuild the frontend.
- Verify feature parity.

## Phase 4 — LangGraph AI agent

- Configure OpenAI integration.
- Implement LangGraph workflows.
- Implement read-only tools.
- Implement financial analysis.
- Implement write tools.
- Implement human approval workflows.
- Implement persistent conversation state.
- Build the chat interface.
- Test complex multi-step operations.

## Phase 5 — Production hardening

- Improve performance and UI polish.
- Complete security improvements.
- Expand automated tests.
- Verify end-to-end workflows.
- Prepare migration tooling.
- Prepare deployment configuration.
- Review production readiness.

For each phase, document:

1. What was implemented.
2. Architectural decisions.
3. Files changed.
4. Tests performed and results.
5. Known limitations.
6. Remaining tasks.

Maintain a persistent implementation plan and progress log in the repository so work can continue across multiple Codex sessions.

---

# PART 12 — Autonomy and execution instructions

I want you to perform the actual implementation, not just produce a plan.

Work autonomously wherever safe.

You are authorized to:

- Create and edit source files.
- Refactor the application.
- Install dependencies.
- Implement APIs.
- Create migrations.
- Write tests.
- Run local development servers.
- Run automated tests.
- Create documentation.
- Make reasonable technical decisions.

However:

- Do not deploy to production.
- Do not modify hxcal.com.
- Do not overwrite or delete existing user data.
- Do not commit credentials.
- Do not execute destructive database operations.
- Do not silently change ambiguous financial rules.
- Do not claim untested functionality works.
- Do not use mock data as a substitute for real backend integration in the finished application.

If external hosting credentials are not configured, continue with work that can be completed locally and provide clear setup instructions for the remaining steps.

Preserve the original V2 implementation and maintain a rollback path.

Use sensible Git checkpoints and avoid unrelated changes.

Only stop when my input is genuinely required.

---

# FINAL OBJECTIVE

Deliver a complete, maintainable, secure, production-deployable Home Expense Calculator V3 with:

1. Modern Next.js and TypeScript frontend.
2. Python/FastAPI backend.
3. Standard PostgreSQL database, completely independent of Supabase.
4. Secure Python-managed authentication.
5. All existing household expense management features preserved.
6. Polished, responsive UI.
7. Advanced LangGraph-powered AI assistant.
8. Complex multi-step natural-language workflows.
9. Safe AI-initiated database modifications with user approval.
10. Comprehensive automated testing.
11. Clear setup, migration, and deployment documentation.

**Start by auditing the repository and creating the implementation plan. Then proceed with the implementation phases autonomously wherever safe.**

Do not stop after producing architecture documents.

Continue building the application, and only request my input for genuinely necessary decisions.

The end goal is a real, usable application—not a prototype, mockup, or incomplete demonstration.