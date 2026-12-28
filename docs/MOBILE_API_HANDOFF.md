# EdVidura LMS — iOS / Mobile API Handoff

Hand this document to external mobile developers together with:

- `docs/postman/EdVidura-Mobile-API.postman_collection.json`
- `docs/postman/EdVidura-*.postman_environment.json`
- `docs/MOBILE_API_COVERAGE.md`
- `docs/edvidura-app-api.openapi.json` (machine-readable contract)
- `docs/postman/README.md` (import steps)

**Do not invent endpoints.** If a feature is missing from OpenAPI / the coverage report, ask the backend team — do not guess URLs.

---

## 1. Base URL and versioning

| Environment | Base URL variable | Typical value |
|---|---|---|
| Local | `{{base_url}}` | `http://127.0.0.1:8000` |
| Safe Demo | `{{base_url}}` | `https://edvidura-demo-app-production.up.railway.app` |
| Staging | `{{base_url}}` | Provided by EdVidura — use Staging environment template |
| Production | `{{base_url}}` | Template only — never commit live production URLs with secrets |

All mobile JSON APIs live under:

```text
{base_url}/api/v1/app/...
{base_url}/api/v1/auth/...
```

There is **no** separate `/api/v2`. The stable response schema id is `edvidura.app.v1`.

Public probes:

- `GET /health` — process health (`ok`, `db_ok`, …)
- `GET /api/v1/app/health` — App API ping (no auth)

---

## 2. Authentication (actual behaviour)

EdVidura mobile auth is **not** email/password JWT with refresh tokens.

### Production path (Moodle LTI)

1. User opens EdVidura from Moodle (LTI 1.3 launch).
2. Backend redirects the client with a short-lived **`code`** query parameter.
3. App calls:

```http
POST /api/v1/auth/exchange
Content-Type: application/json

{ "code": "<one-time-code>" }
```

4. Response envelope:

```json
{
  "ok": true,
  "data": {
    "token": "<session-token>",
    "tenant_id": "<uuid>",
    "subject": "<lms-user-id>",
    "learner_name": "…",
    "is_instructor": false,
    "is_school_admin": false,
    "capabilities": { }
  },
  "error": null
}
```

5. Store `data.token` in the Keychain. Send on every App API call:

```http
Authorization: Bearer <token>
```

Alternate header (same token):

```http
X-EdVidura-Token: <token>
```

### What does **not** exist for mobile

| Feature | Status |
|---|---|
| Password login / registration | Not on App API |
| Refresh token / rotate | **Not supported** — no `refresh_token` field |
| Forgot / reset / change password | Not on App API |
| Long-lived `?token=` query auth | Disabled on production-like (`demo` / staging / production) |

### Demo / local QA only

`GET /api/v1/auth/demo-launch?persona=learner|instructor` returns `302` with `Location: …?code=…`.  
Postman scripts exchange that code automatically.

- Enabled on local development by default.
- On demo/staging/production requires `DEMO_LAUNCH_ENABLED=1`.
- **Never** ship demo-launch or `DEMO_ACCESS_CODE` inside the App Store binary.
- School-admin demo requires **POST** + access code (backend QA only). GET `persona=admin` returns **404**.

### Logout

```http
POST /api/v1/auth/logout
Authorization: Bearer <token>
```

Also delete the token from Keychain. There is nothing to “refresh” afterward.

### Platform admin

Ops routes that use `X-Admin-Key` are **out of scope for iOS**. Do not embed `ADMIN_API_KEY`.

---

## 3. Roles and tenant isolation

Roles come from the **session** after exchange (`is_instructor`, `is_school_admin`), not from a client-supplied claim.

| Role | Typical flags | Examples |
|---|---|---|
| Student | `is_instructor=false` | `/session`, `/home`, `/lessons`, `/quiz`, `/progress` |
| Teacher | `is_instructor=true` | `/teacher/dashboard`, `/classes`, `/analytics`, quiz bank |
| School admin | `is_school_admin=true` | `/school-admin/overview`, institution |

- **Tenant** is bound server-side to the session. Never send a client-chosen `tenant_id` to “switch school”.
- Cross-tenant IDs must fail closed (403 / empty) — see backend authz tests.
- A student must not call teacher-only APIs successfully.

---

## 4. Request / response format

### Envelope (all App API JSON)

Success:

```json
{ "ok": true, "data": { }, "error": null, "meta": { } }
```

Error:

```json
{
  "ok": false,
  "data": null,
  "error": { "code": "auth_required", "message": "…", "details": null }
}
```

Decode against this shape — do **not** assume `{ success, message }`.

### Headers

| Header | Required | Notes |
|---|---|---|
| `Accept: application/json` | Recommended | |
| `Authorization: Bearer …` | Yes for App API (except health) | |
| `Content-Type: application/json` | POST/PUT/PATCH JSON bodies | |
| `X-EdVidura-Token` | Optional alternate | Same token as Bearer |

### Dates / time

Timestamps in JSON are ISO-8601 strings when present. Prefer treating them as UTC unless a field documents otherwise. Display in the learner’s locale on-device.

### Pagination / filtering

Many list endpoints return arrays inside `data` without cursor pagination. Where query params exist (`practice`, `chapter`, `format`, …) they are listed on each Postman request and in OpenAPI. Do not assume `page` / `page_size` unless the OpenAPI parameter list includes them.

### Rate limiting

Middleware returns **429** when exceeded. Approximate App API budget: on the order of **120 req / 60 s** per client key for `/api/v1/app/` (stricter for coach/quiz). Back off with jitter; do not tight-loop.

### Retries / timeouts

| Recommendation | Value |
|---|---|
| Connect timeout | 10–15 s |
| Resource timeout | 30 s (60 s for AI/coach) |
| Retry | Idempotent GET: 1–2 retries on 429/502/503 with exponential backoff |
| Do not retry | POST quiz submit / exchange without idempotency strategy |

---

## 5. Important product modules (implemented)

Use Postman folders + OpenAPI for full detail. High-level:

| Area | Paths |
|---|---|
| Session / home | `GET /api/v1/app/session`, `/home` |
| Lessons | `GET/POST /api/v1/app/lessons…` |
| Progress | `GET /api/v1/app/progress` |
| Quiz | `GET /api/v1/app/quiz`, `POST …/quiz/submit` |
| Attempts | `GET /api/v1/app/attempts` |
| Manuals / PeBL | `/api/v1/app/manuals…` |
| Assignments | `GET /api/v1/app/assignments` |
| Files | `/api/v1/app/files…` |
| Coach | `POST /api/v1/app/coach` |
| Teacher | `/teacher/dashboard`, `/classes`, `/students`, `/analytics`, … |

### Explicit gaps (do not invent)

- Attendance REST API
- Notifications inbox / push registration API
- Password auth suite
- Full assignment “upload submission” lifecycle beyond files + assignments list

---

## 6. HTTP status codes

| Code | Meaning for clients |
|---|---|
| 200 / 201 | Success; check `ok === true` |
| 400 | Bad input (`error.code`) |
| 401 | Missing/invalid/expired session — re-launch via LTI |
| 403 | Authenticated but forbidden (role, capability, assignment) |
| 404 | Unknown resource |
| 406 | e.g. file not JSON |
| 422 | Validation (rare; prefer 400 envelope) |
| 429 | Rate limited |
| 500 | Server error — retry carefully |

---

## 7. Swift examples (match real contracts)

### GET with Bearer

```swift
func getSession(baseURL: URL, token: String) async throws -> AppEnvelope<SessionData> {
    var req = URLRequest(url: baseURL.appendingPathComponent("api/v1/app/session"))
    req.httpMethod = "GET"
    req.setValue("application/json", forHTTPHeaderField: "Accept")
    req.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization")
    let (data, resp) = try await URLSession.shared.data(for: req)
    try Self.throwIfNeeded(resp, data: data)
    return try JSONDecoder().decode(AppEnvelope<SessionData>.self, from: data)
}
```

### POST JSON (auth exchange)

```swift
struct ExchangeBody: Encodable { let code: String }

func exchange(baseURL: URL, code: String) async throws -> AppEnvelope<SessionData> {
    var req = URLRequest(url: baseURL.appendingPathComponent("api/v1/auth/exchange"))
    req.httpMethod = "POST"
    req.setValue("application/json", forHTTPHeaderField: "Accept")
    req.setValue("application/json", forHTTPHeaderField: "Content-Type")
    req.httpBody = try JSONEncoder().encode(ExchangeBody(code: code))
    let (data, resp) = try await URLSession.shared.data(for: req)
    try Self.throwIfNeeded(resp, data: data)
    return try JSONDecoder().decode(AppEnvelope<SessionData>.self, from: data)
}
```

### Codable envelope

```swift
struct AppEnvelope<T: Decodable>: Decodable {
    let ok: Bool
    let data: T?
    let error: AppErrorBody?
    let meta: [String: JSONValue]?
}

struct AppErrorBody: Decodable {
    let code: String
    let message: String
}

struct SessionData: Decodable {
    let token: String
    let tenant_id: String
    let subject: String
    let learner_name: String?
    let is_instructor: Bool
    let is_school_admin: Bool
    // decode additional fields as needed from OpenAPI examples
}
```

### Status handling

```swift
static func throwIfNeeded(_ resp: URLResponse, data: Data) throws {
    guard let http = resp as? HTTPURLResponse else { return }
    switch http.statusCode {
    case 200, 201, 204: return
    case 401: throw APIError.unauthorized
    case 403: throw APIError.forbidden
    case 404: throw APIError.notFound
    case 422, 400:
        let env = try? JSONDecoder().decode(AppEnvelope<Empty>.self, from: data)
        throw APIError.client(code: env?.error?.code ?? "error", message: env?.error?.message ?? "Bad request")
    case 429: throw APIError.rateLimited
    default: throw APIError.server(http.statusCode)
    }
}
```

### Multipart upload

Prefer OpenAPI for the exact field names on any multipart route. Pattern:

```swift
func upload(baseURL: URL, token: String, fileURL: URL) async throws {
    let boundary = "Boundary-\(UUID().uuidString)"
    var req = URLRequest(url: baseURL.appendingPathComponent("api/v1/app/files"))
    req.httpMethod = "POST"
    req.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization")
    req.setValue("multipart/form-data; boundary=\(boundary)", forHTTPHeaderField: "Content-Type")
    // Build multipart body per OpenAPI; many file writes are JSON POST — check the operation.
    // …
}
```

> Many “file” operations on EdVidura are **JSON** `POST /api/v1/app/files` or stream GETs — verify the operation before assuming multipart.

### Token storage

- Store `token` in Keychain (not UserDefaults).
- Clear on logout and on persistent 401 after re-launch failure.
- No refresh token rotation loop.

---

## 8. Postman automation

1. Import collection + an environment (`Local` or `Demo`).
2. Run **Obtain learner (student) token** (or instructor).
3. Scripts set `access_token`, `tenant_id`, `user_id`, `class_id`.
4. Subsequent folders send Bearer automatically.
5. **Logout** clears token variables.

Never export environments that contain real tokens into Git.

---

## 9. Backend changes that would unblock iOS

Listed in `docs/MOBILE_API_COVERAGE.md` (attendance, notifications, richer assignment submit, native password auth if product requires offline LMS login without Moodle).

Until those ship, integrate only what OpenAPI lists.

---

## 10. Contact / regeneration

```bash
python scripts/export_app_openapi.py
python scripts/generate_mobile_postman.py
```

OpenAPI interactive docs (`/docs`) are available on non-production hosts when enabled.
