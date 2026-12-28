"""One-shot generator for Practice Journey Postman examples."""
from __future__ import annotations

from pathlib import Path

base = Path("postman/collections/EdVidura App API/api-v1/app/practice-journey")
requests = [
    (
        "List Tasks",
        "GET",
        "{{baseUrl}}/api/v1/app/practice-journey/tasks",
        None,
        '{"ok":true,"data":{"tasks":[{"id":"weld_fillet_flat","scenario":"welding","title":"Fillet weld — flat","media_kind":"photo"}]},"error":null}',
        False,
    ),
    (
        "Get Learner",
        "GET",
        "{{baseUrl}}/api/v1/app/practice-journey/learner?subject=student-demo",
        {"subject": "student-demo"},
        '{"ok":true,"data":{"learner":{"subject":"student-demo","theory_done":false,"safety_done":false,"drills_done":false,"pace":"normal","streak_days":0}},"error":null}',
        False,
    ),
    (
        "Complete Prerequisites",
        "POST",
        "{{baseUrl}}/api/v1/app/practice-journey/prerequisites",
        None,
        '{"ok":true,"data":{"learner":{"subject":"student-demo","theory_done":true,"safety_done":true,"drills_done":true,"safety_confirmed_by":"instructor-demo","consent_recording":true,"pace":"normal"}},"error":null}',
        True,
    ),
    (
        "Submit Evidence",
        "POST",
        "{{baseUrl}}/api/v1/app/practice-journey/submit",
        None,
        '{"ok":true,"data":{"ok":true,"queued":true,"evidence":{"id":"00000000-0000-0000-0000-000000000001","task_id":"weld_fillet_flat","status":"queued","media_ref":"weld_uneven_bead_01.jpg"}},"error":null}',
        True,
    ),
    (
        "List Queue",
        "GET",
        "{{baseUrl}}/api/v1/app/practice-journey/queue?include_pretend=false",
        {"include_pretend": "false"},
        '{"ok":true,"data":{"queue":[]},"error":null}',
        False,
    ),
    (
        "Get Journey",
        "GET",
        "{{baseUrl}}/api/v1/app/practice-journey/journey?subject=student-demo",
        {"subject": "student-demo"},
        '{"ok":true,"data":{"subject":"student-demo","items":[]},"error":null}',
        False,
    ),
    (
        "List Evidence",
        "GET",
        "{{baseUrl}}/api/v1/app/practice-journey/evidence?subject=student-demo&include_pretend=false",
        {"subject": "student-demo", "include_pretend": "false"},
        '{"ok":true,"data":{"items":[]},"error":null}',
        False,
    ),
    (
        "Decide Evidence",
        "POST",
        "{{baseUrl}}/api/v1/app/practice-journey/decide",
        None,
        '{"ok":true,"data":{"ok":true,"evidence":{"id":"00000000-0000-0000-0000-000000000001","status":"decided","decision":{"decision":"reinforce"}}},"error":null}',
        True,
    ),
    (
        "Get Readiness",
        "GET",
        "{{baseUrl}}/api/v1/app/practice-journey/readiness?subject=student-demo",
        {"subject": "student-demo"},
        '{"ok":true,"data":{"readiness":{"subject":"student-demo","attempts":0,"decided":0,"advanced":0,"reinforce_loops":0,"ready_note":"Readiness snapshot only — not a certificate."}},"error":null}',
        False,
    ),
]

val = """{
  "ok": false,
  "data": null,
  "error": {
    "code": "validation_error",
    "message": "validation failed"
  }
}"""


def indent_block(text: str, prefix: str = "      ") -> str:
    return "\n".join(prefix + line for line in text.splitlines())


for name, method, url, query, success, has_body in requests:
    exdir = base / ".resources" / f"{name}.resources" / "examples"
    exdir.mkdir(parents=True, exist_ok=True)
    qyaml = ""
    if query:
        lines = ["  queryParams:"] + [f'    {k}: "{v}"' for k, v in query.items()]
        qyaml = "\n".join(lines) + "\n"
    headers = """  headers:
    - key: Authorization
      value: Bearer <token>
      description: "Added as a part of security scheme: bearer"
    - key: Accept
      value: application/json
"""
    if has_body:
        headers += """    - key: Content-Type
      value: application/json
"""
    body = """  body:
    type: text
    content: ""
"""
    if has_body:
        body = """  body:
    type: json
    content: "{}"
"""
    for fname, status, status_text, content, order in [
        ("Successful Response.example.yaml", 200, "OK", success, 1000),
        ("Validation Error.example.yaml", 422, "Unprocessable Entity (WebDAV) (RFC 4918)", val, 2000),
    ]:
        text = f"""$kind: http-example
request:
  url: "{url}"
  method: {method}
{headers}{qyaml}{body}response:
  statusCode: {status}
  statusText: {status_text}
  headers:
    Content-Type: application/json
  body:
    type: json
    content: |-
{indent_block(content)}
order: {order}
"""
        (exdir / fname).write_text(text, encoding="utf-8")
    print("wrote", name)

print("done")
