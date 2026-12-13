"use strict";

/*
 * Dashboard logic. All text is inserted with textContent (never innerHTML),
 * so machine names coming from the database cannot inject markup (XSS-safe).
 */

const API_MACHINES = "/api/machines";
const API_UPDATE = "/api/maintenance-update";

const els = {
  body: document.getElementById("machine-body"),
  total: document.getElementById("count-total"),
  overdue: document.getElementById("count-overdue"),
  ok: document.getElementById("count-ok"),
  message: document.getElementById("message"),
  refresh: document.getElementById("refresh-btn"),
  today: document.getElementById("today-label"),
  dialog: document.getElementById("update-dialog"),
  form: document.getElementById("update-form"),
  dialogMachine: document.getElementById("dialog-machine"),
  dateInput: document.getElementById("maintenance-date"),
  dialogError: document.getElementById("dialog-error"),
  cancel: document.getElementById("cancel-btn"),
  save: document.getElementById("save-btn"),
};

let selectedMachineId = null;
let messageTimer = null;

function todayIso() {
  const d = new Date();
  const month = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${d.getFullYear()}-${month}-${day}`;
}

function showMessage(text, type) {
  clearTimeout(messageTimer);
  els.message.textContent = text;
  els.message.className = `message ${type}`;
  messageTimer = setTimeout(() => els.message.classList.add("hidden"), 6000);
}

function makeCell(label, text) {
  const td = document.createElement("td");
  td.dataset.label = label;
  td.textContent = text;
  return td;
}

function dueNote(machine) {
  const days = machine.days_until_due;
  if (days < 0) return `${Math.abs(days)} day(s) overdue`;
  if (days === 0) return "Due today";
  return `Due in ${days} day(s)`;
}

function renderMachines(machines) {
  const overdueCount = machines.filter((m) => m.status === "OVERDUE").length;
  els.total.textContent = machines.length;
  els.overdue.textContent = overdueCount;
  els.ok.textContent = machines.length - overdueCount;

  els.body.replaceChildren();
  if (machines.length === 0) {
    const tr = document.createElement("tr");
    const td = document.createElement("td");
    td.colSpan = 6;
    td.className = "empty";
    td.textContent = "No machines found.";
    tr.appendChild(td);
    els.body.appendChild(tr);
    return;
  }

  machines.forEach((m) => {
    const isOverdue = m.status === "OVERDUE";
    const tr = document.createElement("tr");
    tr.className = isOverdue ? "overdue" : "on-track";

    tr.appendChild(makeCell("Machine", m.machine_name));
    tr.appendChild(makeCell("Last Maintenance", m.last_maintenance_date));
    tr.appendChild(makeCell("Interval (days)", m.maintenance_interval_days));

    const dueTd = makeCell("Next Due", m.next_due_date);
    const note = document.createElement("span");
    note.className = "due-note";
    note.textContent = dueNote(m);
    dueTd.appendChild(note);
    tr.appendChild(dueTd);

    const statusTd = document.createElement("td");
    statusTd.dataset.label = "Status";
    const badge = document.createElement("span");
    badge.className = `badge ${isOverdue ? "badge-overdue" : "badge-ok"}`;
    badge.textContent = m.status;
    statusTd.appendChild(badge);
    tr.appendChild(statusTd);

    const actionTd = document.createElement("td");
    actionTd.dataset.label = "Action";
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "btn btn-primary";
    btn.textContent = "Update";
    btn.addEventListener("click", () => openDialog(m));
    actionTd.appendChild(btn);
    tr.appendChild(actionTd);

    els.body.appendChild(tr);
  });
}

async function loadMachines() {
  els.refresh.disabled = true;
  try {
    const response = await fetch(API_MACHINES);
    if (!response.ok) throw new Error(`Server responded with status ${response.status}`);
    renderMachines(await response.json());
  } catch (err) {
    els.body.replaceChildren();
    const tr = document.createElement("tr");
    const td = document.createElement("td");
    td.colSpan = 6;
    td.className = "empty";
    td.textContent = "Could not load machines.";
    tr.appendChild(td);
    els.body.appendChild(tr);
    showMessage(`Failed to load machines: ${err.message}`, "error");
  } finally {
    els.refresh.disabled = false;
  }
}

function openDialog(machine) {
  selectedMachineId = machine.id;
  els.dialogMachine.textContent = machine.machine_name;
  els.dateInput.max = todayIso();
  els.dateInput.value = todayIso();
  els.dialogError.classList.add("hidden");
  els.dialog.showModal();
}

function closeDialog() {
  els.dialog.close();
  selectedMachineId = null;
}

async function submitUpdate(event) {
  event.preventDefault();
  const chosen = els.dateInput.value;
  if (!chosen) {
    els.dialogError.textContent = "Please choose a date.";
    els.dialogError.classList.remove("hidden");
    return;
  }

  els.save.disabled = true;
  try {
    const response = await fetch(API_UPDATE, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id: selectedMachineId, last_maintenance_date: chosen }),
    });
    const data = await response.json();
    if (!response.ok) {
      const detail = data.details && data.details.length ? data.details[0].message : "";
      throw new Error(detail ? `${data.error}: ${detail}` : data.error || "Update failed");
    }
    closeDialog();
    showMessage(data.message, "success");
    await loadMachines();
  } catch (err) {
    els.dialogError.textContent = err.message;
    els.dialogError.classList.remove("hidden");
  } finally {
    els.save.disabled = false;
  }
}

els.refresh.addEventListener("click", loadMachines);
els.cancel.addEventListener("click", closeDialog);
els.form.addEventListener("submit", submitUpdate);

els.today.textContent = `Today: ${todayIso()}`;
loadMachines();
