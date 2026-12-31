# API review notes

All routes are under `/api`. Browser requests use the same-origin Next proxy. Mutations require an allowed Origin and authenticated financial operations also require the `x-csrf-token` returned by session/login. Ownership comes from the server session; clients cannot select another household. Request schemas reject unknown fields. Amounts are decimal strings, rounded/displayed by backend financial services.

Authentication routes: POST `/auth/signup`, `/auth/login`, `/auth/logout`, `/auth/forgot-password`, `/auth/reset-password`; GET `/auth/session`. New signup uses strict email validation; existing login/recovery accepts syntactically valid legacy local-domain addresses. SMTP delivery is local Mailpit in development. No recovery-token inbox is exposed by the application API.

Financial routes, input schemas and OpenAPI are defined in `backend/app/api/household.py` and `backend/app/schemas/household.py`. Use the running backend's `/docs` to inspect the exact current contract. Reports return backend-calculated totals; category details return `items` and `subtotal`. Dashboard/report slices include their backend percentage. Avatar routes are GET/PUT/DELETE `/profile/avatar`, with multipart upload for PUT.

Financial clients may send a UUID `Idempotency-Key`. A receipt binds the authenticated household, method, path, query and exact raw body. An identical retry returns its original result; a differing request under the same key returns409. Receipt and financial mutation commit together. Versions independently reject stale updates. The frontend retains a failed write's key for retry, clearing it after success or definitive client failure. An initial request without a key remains supported.

AI routes are defined in `backend/app/api/agent.py`. Conversation IDs, message cursors, proposal IDs and approvals are scope-checked. Chat uses a client request UUID; retrying identical content does not create a second user turn. Approval requires the stored proposal ID, exact SHA-256 digest and strict boolean decision. A plain chat reply cannot approve. Financial execution has a unique receipt independent of graph checkpoint persistence.

`GET /api/health` is liveness and `/api/ready` checks database availability. The assistant libraries load in the background after startup; if that load fails, `/api/ready` returns 503 `assistant unavailable` and assistant requests return 500. While they are still loading it reports ready. OpenAPI is the executable schema reference, not a claim of public integration stability. No bearer-token public API is provided.
