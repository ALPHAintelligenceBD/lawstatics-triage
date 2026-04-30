const sendersList = document.getElementById("senders-list");
const importSender = document.getElementById("import-sender");
const importResult = document.getElementById("import-result");
const runResult = document.getElementById("run-result");

function setText(el, value) {
  el.textContent = typeof value === "string" ? value : JSON.stringify(value, null, 2);
}

async function apiFetch(url, options = {}) {
  const res = await fetch(url, options);
  let payload = null;
  const contentType = res.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    payload = await res.json();
  } else {
    payload = await res.text();
  }
  if (!res.ok) {
    throw new Error(typeof payload === "string" ? payload : JSON.stringify(payload));
  }
  return payload;
}

function renderSenders(senders) {
  if (!senders.length) {
    sendersList.innerHTML = "<p>No sender profiles yet.</p>";
    importSender.innerHTML = "";
    return;
  }

  importSender.innerHTML = senders
    .map((s) => `<option value="${s.id}">${s.id} - ${s.name} (${s.from_email})</option>`)
    .join("");

  const rows = senders
    .map((s) => {
      const tagClass = s.is_active ? "ok" : "off";
      const tagText = s.is_active ? "active" : "inactive";
      return `
        <tr>
          <td>${s.id}</td>
          <td>${s.name}</td>
          <td>${s.from_email}</td>
          <td>${s.smtp_host}:${s.smtp_port}</td>
          <td><span class="tag ${tagClass}">${tagText}</span></td>
          <td><button data-test-id="${s.id}">Test SMTP</button></td>
        </tr>
      `;
    })
    .join("");

  sendersList.innerHTML = `
    <table>
      <thead><tr><th>ID</th><th>Name</th><th>From</th><th>SMTP</th><th>Status</th><th>Action</th></tr></thead>
      <tbody>${rows}</tbody>
    </table>
  `;

  sendersList.querySelectorAll("button[data-test-id]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const id = btn.getAttribute("data-test-id");
      try {
        const result = await apiFetch(`/api/v2/senders/${id}/test-smtp`, { method: "POST" });
        setText(runResult, result);
      } catch (err) {
        setText(runResult, `SMTP test failed: ${err.message}`);
      }
    });
  });
}

async function refreshSenders() {
  try {
    const senders = await apiFetch("/api/v2/senders");
    renderSenders(senders);
  } catch (err) {
    setText(runResult, `Failed to load senders: ${err.message}`);
  }
}

document.getElementById("sender-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.target;
  const payload = {
    name: form.name.value,
    from_name: form.from_name.value,
    from_email: form.from_email.value,
    smtp_host: form.smtp_host.value,
    smtp_port: Number(form.smtp_port.value),
    smtp_user: form.smtp_user.value,
    smtp_password: form.smtp_password.value,
    use_tls: form.use_tls.checked,
    is_active: form.is_active.checked,
  };

  try {
    const result = await apiFetch("/api/v2/senders", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    setText(runResult, result);
    form.reset();
    form.smtp_port.value = "587";
    form.use_tls.checked = true;
    form.is_active.checked = true;
    await refreshSenders();
  } catch (err) {
    setText(runResult, `Sender create failed: ${err.message}`);
  }
});

document.getElementById("import-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.target;
  const fd = new FormData(form);
  try {
    const result = await apiFetch("/api/v2/runs/import-stage2", {
      method: "POST",
      body: fd,
    });
    setText(importResult, result);
    if (result.run_id) {
      document.getElementById("run-id").value = result.run_id;
    }
  } catch (err) {
    setText(importResult, `Import failed: ${err.message}`);
  }
});

async function runAction(action) {
  const runId = document.getElementById("run-id").value;
  if (!runId) {
    setText(runResult, "Provide a run ID first.");
    return;
  }

  try {
    if (action === "validation") {
      const result = await apiFetch(`/api/v2/runs/${runId}/validation`);
      setText(runResult, result);
      return;
    }
    if (action === "status") {
      const result = await apiFetch(`/api/v2/runs/${runId}/status`);
      setText(runResult, result);
      return;
    }
    if (action === "attempts") {
      const result = await apiFetch(`/api/v2/runs/${runId}/attempts`);
      setText(runResult, result);
      return;
    }
    if (action === "export") {
      window.open(`/api/v2/exports/${runId}`, "_blank");
      return;
    }

    const routeMap = {
      confirm: "confirm",
      start: "start",
      pause: "pause",
      resume: "resume",
      stop: "stop",
    };
    const route = routeMap[action];
    const result = await apiFetch(`/api/v2/runs/${runId}/${route}`, { method: "POST" });
    setText(runResult, result);
  } catch (err) {
    setText(runResult, `${action} failed: ${err.message}`);
  }
}

document.querySelectorAll("#run-controls button[data-action]").forEach((btn) => {
  btn.addEventListener("click", () => runAction(btn.getAttribute("data-action")));
});

refreshSenders();

