const API = "/api/v1";
const TENANT = "00000000-0000-0000-0000-000000000001";

const $ = (sel, el = document) => el.querySelector(sel);
const $$ = (sel, el = document) => [...el.querySelectorAll(sel)];

function show(el, data, { pretty = false } = {}) {
  el.hidden = false;
  if (pretty && data && typeof data === "object") {
    el.classList.add("pretty");
    el.innerHTML = renderPretty(data);
  } else {
    el.classList.remove("pretty");
    el.textContent = typeof data === "string" ? data : JSON.stringify(data, null, 2);
  }
}

function renderPretty(data) {
  if (data.students) {
    const rows = data.students
      .map(
        (s) =>
          `<li><strong>${s.type}</strong> — stall: ${s.stall_stage || "none"}, decisions: ${s.instructor_decisions}, loops: ${s.loops}</li>`
      )
      .join("");
    return `<h3>Pretend run</h3><p>Seed ${data.seed} · ${data.scenario} · ${data.new_decisions_used} new decisions</p><ul>${rows}</ul>`;
  }
  if (data.items && data.subject !== undefined) {
    const rows = (data.items || [])
      .map((it) => {
        const d = it.decision?.decision || it.evidence?.status;
        const title = it.task?.title || "task";
        return `<li><strong>${title}</strong> — ${d}${it.reinforce_plan ? " · reinforce plan ready" : ""}</li>`;
      })
      .join("");
    return `<h3>Journey for ${data.subject}</h3><p>${data.count} items</p><ul>${rows || "<li>No items yet</li>"}</ul><p class="meta">${data.readiness_note || ""}</p>`;
  }
  if (data.disclaimer) {
    return `<h3>Readiness report</h3><p>${data.disclaimer}</p><p>Cells passed: ${(data.levels_or_cells_passed || []).join(", ") || "none"}</p><p>Certificate? <strong>${data.is_certificate}</strong></p>`;
  }
  if (data.ok === false) {
    return `<h3>Not queued</h3><p>${data.reason || "Rejected"}</p>`;
  }
  if (data.evaluation) {
    const findings = (data.evaluation.findings || [])
      .map((f) => `<li><strong>${f.skill}</strong> (${f.severity}) — ${f.what_seen}</li>`)
      .join("");
    return `<h3>Submitted</h3><p>${data.note || ""}</p><p>Surface check only: <strong>${!!data.surface_check_only}</strong></p><ul>${findings}</ul>`;
  }
  if (data.decision) {
    const steps = (data.reinforce_plan?.steps || [])
      .map((s) => `<li>${s.kind}: ${s.label}</li>`)
      .join("");
    return `<h3>Decision: ${data.decision.decision}</h3><p>${data.student_message || ""}</p>${data.soundness_note ? `<p>${data.soundness_note}</p>` : ""}<ul>${steps}</ul>`;
  }
  return `<pre>${JSON.stringify(data, null, 2)}</pre>`;
}

async function api(path, opts = {}) {
  const res = await fetch(`${API}${path}`, {
    headers: { "Content-Type": "application/json", ...(opts.headers || {}) },
    ...opts,
  });
  const text = await res.text();
  let data;
  try {
    data = text ? JSON.parse(text) : {};
  } catch {
    data = { raw: text };
  }
  if (!res.ok) {
    const detail = data.detail || data.message || res.statusText;
    throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  return data;
}

async function loadTasks() {
  const data = await api(`/tasks?tenant_id=${TENANT}`);
  const sel = $("#task");
  const current = sel.value;
  sel.innerHTML = "";
  for (const t of data.tasks || []) {
    const opt = document.createElement("option");
    opt.value = t.id;
    opt.textContent = `${t.scenario}: ${t.title}`;
    sel.appendChild(opt);
  }
  if (current) sel.value = current;
  return data.tasks || [];
}

$$(".tab").forEach((btn) => {
  btn.addEventListener("click", () => {
    $$(".tab").forEach((b) => b.classList.remove("active"));
    $$(".panel").forEach((p) => p.classList.remove("active"));
    btn.classList.add("active");
    $(`#panel-${btn.dataset.tab}`).classList.add("active");
    if (btn.dataset.tab === "instructor") refreshQueue();
  });
});

$("#btn-seed").addEventListener("click", async () => {
  try {
    const data = await api("/tasks/seed", {
      method: "POST",
      body: JSON.stringify({ tenant_id: TENANT }),
    });
    await loadTasks();
    $("#setup-status").textContent = `Seeded ${data.tasks.length} tasks. Photo tip: ${data.photo_guide[0]}`;
  } catch (err) {
    $("#setup-status").textContent = err.message;
  }
});

$("#btn-prereq").addEventListener("click", async () => {
  const subject = $("#subject").value.trim();
  try {
    await api("/prerequisites", {
      method: "POST",
      body: JSON.stringify({
        tenant_id: TENANT,
        subject,
        theory: true,
        safety: true,
        drills: true,
        consent_recording: true,
      }),
    });
    $("#setup-status").textContent = `Unlocked ${subject} for live practice.`;
  } catch (err) {
    $("#setup-status").textContent = err.message;
  }
});

$("#submit-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const out = $("#submit-result");
  try {
    const data = await api("/submit", {
      method: "POST",
      body: JSON.stringify({
        tenant_id: TENANT,
        task_id: $("#task").value,
        subject: $("#subject").value.trim(),
        media_ref: $("#media").value.trim(),
        learner_name: $("#subject").value.trim(),
      }),
    });
    show(out, data, { pretty: true });
    $("#journey-subject").value = $("#subject").value.trim();
  } catch (err) {
    show(out, err.message);
  }
});

async function refreshQueue() {
  const box = $("#queue");
  box.innerHTML = `<div class="queue-empty">Loading…</div>`;
  try {
    const data = await api(`/queue?tenant_id=${TENANT}&pretend=false`);
    const items = data.items || [];
    if (!items.length) {
      box.innerHTML = `<div class="queue-empty">Queue is empty. Submit usable evidence from the Student tab.</div>`;
      return;
    }
    box.innerHTML = "";
    for (const item of items) {
      box.appendChild(renderQueueItem(item));
    }
  } catch (err) {
    box.innerHTML = `<div class="queue-empty">${err.message}</div>`;
  }
}

function renderQueueItem(item) {
  const ev = item.evidence || {};
  const task = item.task || {};
  const evaluation = item.evaluation || {};
  const card = document.createElement("article");
  card.className = "queue-item";
  const waitBadge = item.waiting_warning
    ? `<span class="badge warn">waiting ${item.waiting_hours}h</span>`
    : `<span class="badge steel">${item.waiting_hours || 0}h wait</span>`;
  const surface = evaluation.surface_check_only
    ? `<span class="badge warn">surface check only</span>`
    : "";
  const findings = (evaluation.findings || [])
    .map(
      (f) =>
        `<li><strong>${f.skill}</strong> · ${f.severity}<br>${f.what_seen}${f.where ? ` <span class="meta">@ ${f.where}</span>` : ""}</li>`
    )
    .join("");
  const draft = evaluation.suggested_comment || "Good effort — next, focus on the flagged skill.";
  card.innerHTML = `
    <header>
      <div>
        <h3>${task.title || "Task"}</h3>
        <p class="meta">${ev.subject} · ${ev.media_ref} · ${task.scenario || ""}</p>
      </div>
      <div>${waitBadge} ${surface}</div>
    </header>
    <ul class="findings">${findings || "<li>No findings (AI unsure / clean)</li>"}</ul>
    ${item.comparison ? `<p class="meta">vs previous: <strong>${item.comparison.trend}</strong></p>` : ""}
    <div class="decide-row">
      <label>Message to learner
        <textarea data-msg>${draft}</textarea>
      </label>
      <label>In-person notes
        <input data-notes placeholder="Optional — stance, torch handling…" />
      </label>
      <div class="decide-btns">
        <button type="button" class="btn small primary" data-decision="reinforce">Reinforce</button>
        <button type="button" class="btn small ghost" data-decision="advance">Advance</button>
        <button type="button" class="btn small ghost" data-decision="repeat">Repeat</button>
        <button type="button" class="btn small ghost" data-decision="coach_in_person">Coach in person</button>
      </div>
    </div>
  `;
  card.querySelectorAll("[data-decision]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const message = card.querySelector("[data-msg]").value.trim();
      const notes = card.querySelector("[data-notes]").value.trim();
      try {
        btn.disabled = true;
        const data = await api("/decide", {
          method: "POST",
          body: JSON.stringify({
            tenant_id: TENANT,
            evidence_id: ev.id,
            instructor_subject: "teacher-demo",
            decision: btn.dataset.decision,
            message,
            in_person_notes: notes,
            confirm_level_unlock: btn.dataset.decision === "advance",
            soundness_from_instructor: btn.dataset.decision === "advance",
          }),
        });
        show($("#decide-result"), data, { pretty: true });
        await refreshQueue();
      } catch (err) {
        show($("#decide-result"), err.message);
        btn.disabled = false;
      }
    });
  });
  return card;
}

$("#btn-refresh-queue").addEventListener("click", refreshQueue);

$("#btn-journey").addEventListener("click", async () => {
  const subject = $("#journey-subject").value.trim();
  try {
    const data = await api(`/journey?tenant_id=${TENANT}&subject=${encodeURIComponent(subject)}`);
    show($("#journey-result"), data, { pretty: true });
  } catch (err) {
    show($("#journey-result"), err.message);
  }
});

$("#btn-readiness").addEventListener("click", async () => {
  const subject = $("#journey-subject").value.trim();
  try {
    const data = await api(`/readiness?tenant_id=${TENANT}&subject=${encodeURIComponent(subject)}`);
    show($("#journey-result"), data, { pretty: true });
  } catch (err) {
    show($("#journey-result"), err.message);
  }
});

$("#btn-pretend").addEventListener("click", async () => {
  try {
    const data = await api("/pretend/run", {
      method: "POST",
      body: JSON.stringify({
        tenant_id: TENANT,
        seed: Number($("#pretend-seed").value) || 7,
        scenario: $("#pretend-scenario").value,
      }),
    });
    show($("#pretend-result"), data.report || data, { pretty: true });
  } catch (err) {
    show($("#pretend-result"), err.message);
  }
});

(async function boot() {
  try {
    await loadTasks();
    if (!$("#task").options.length) {
      $("#setup-status").textContent = "No tasks yet — click Seed programme tasks.";
    } else {
      $("#setup-status").textContent = `${$("#task").options.length} tasks ready. Unlock the learner, then submit.`;
    }
  } catch {
    $("#setup-status").textContent = "Could not load tasks — is the API running?";
  }
})();
