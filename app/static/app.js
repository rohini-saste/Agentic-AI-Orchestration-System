import { FactoryTwin3D } from '/static/twin3d.js';

let selectedMachineId = 'CNC_01';
let latestPayload = null;
let currentApprovalIncidentId = null;
let chart = null;

const els = {
  llmBadge: document.getElementById('llm-mode-badge'),
  healthBadge: document.getElementById('health-badge'),
  wsBadge: document.getElementById('ws-badge'),
  tickCounter: document.getElementById('tick-counter'),
  agentCards: document.getElementById('agent-cards'),
  agentFeed: document.getElementById('agent-feed'),
  lastBusTopic: document.getElementById('last-bus-topic'),
  machineSelect: document.getElementById('machine-select'),
  faultMachine: document.getElementById('fault-machine'),
  faultType: document.getElementById('fault-type'),
  selectedLabel: document.getElementById('selected-machine-label'),
  workflowTimeline: document.getElementById('workflow-timeline'),
  incidentTbody: document.getElementById('incident-tbody'),
  sidePanel: document.getElementById('machine-side-panel'),
  spTitle: document.getElementById('sp-title'),
  spBody: document.getElementById('sp-body'),
  approvalModal: document.getElementById('approval-modal'),
  apTitle: document.getElementById('ap-title'),
  apBody: document.getElementById('ap-body'),
  apModifySelect: document.getElementById('ap-modify-select'),
  apNotes: document.getElementById('ap-notes'),
  btnRandom: document.getElementById('btn-random'),
};

const twin = new FactoryTwin3D(
  document.getElementById('twin-container'),
  document.getElementById('twin-labels'),
  (machineId) => selectMachine(machineId, true)
);

function initChart() {
  const ctx = document.getElementById('telemetry-chart').getContext('2d');
  chart = new Chart(ctx, {
    type: 'line',
    data: {
      labels: [],
      datasets: [
        { label: 'Temp (°C)', data: [], borderColor: '#f59e0b', tension: 0.25, pointRadius: 1.5 },
        { label: 'Vibration (mm/s)', data: [], borderColor: '#ef4444', tension: 0.25, pointRadius: 1.5 },
        { label: 'Current (A)', data: [], borderColor: '#06b6d4', tension: 0.25, pointRadius: 1.5 },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      animation: false,
      scales: {
        x: { ticks: { color: '#64748b', maxTicksLimit: 8 }, grid: { color: '#e2e8f0' } },
        y: { ticks: { color: '#64748b' }, grid: { color: '#e2e8f0' } },
      },
      plugins: { legend: { labels: { color: '#0f172a', boxWidth: 12 } } },
    },
  });
}

async function refreshTelemetryChart() {
  if (!chart) return;
  try {
    const res = await fetch(`/api/telemetry/${selectedMachineId}?limit=40`);
    if (!res.ok) return;
    const rows = await res.json();
    chart.data.labels = rows.map((r) => new Date(r.timestamp).toLocaleTimeString());
    chart.data.datasets[0].data = rows.map((r) => r.temperature);
    chart.data.datasets[1].data = rows.map((r) => r.vibration);
    chart.data.datasets[2].data = rows.map((r) => r.motor_current);
    chart.update();
  } catch (e) {
    console.warn('Chart fetch failed', e);
  }
}

function selectMachine(machineId, openSidePanel = false) {
  selectedMachineId = machineId;
  els.selectedLabel.textContent = machineId;
  els.machineSelect.value = machineId;
  refreshTelemetryChart();
  if (openSidePanel && latestPayload) {
    const m = latestPayload.factory.machines.find((x) => x.machine_id === machineId);
    if (m) renderSidePanel(m);
  }
}

function renderSidePanel(m) {
  els.sidePanel.classList.remove('hidden');
  els.spTitle.textContent = `${m.machine_id} (${m.line_id})`;
  const t = m.telemetry;
  els.spBody.innerHTML = `
    <div><b>Status:</b> ${m.status} (Speed ${m.speed_percent}%)</div>
    <div><b>Temp:</b> ${t.temperature} °C | <b>Vib:</b> ${t.vibration} mm/s</div>
    <div><b>Current:</b> ${t.motor_current} A | <b>Press:</b> ${t.pressure} bar</div>
    <div><b>RPM:</b> ${t.rpm} | <b>Defect:</b> ${t.defect_rate}%</div>
    <div><b>Risk Score:</b> ${(m.risk_score * 100).toFixed(0)}% | <b>RUL:</b> ${m.rul_hours}h</div>
    ${m.recommended_action ? `<div><b>Action:</b> ${m.recommended_action}</div>` : ''}
  `;
}

function populateMachineDropdowns(machines) {
  if (els.machineSelect.options.length > 0) return;
  for (const m of machines) {
    els.machineSelect.add(new Option(`${m.machine_id} (${m.line_id})`, m.machine_id));
    els.faultMachine.add(new Option(`${m.machine_id} (${m.line_id})`, m.machine_id));
  }
  els.machineSelect.value = selectedMachineId;
}

function renderDashboard(payload) {
  latestPayload = payload;
  populateMachineDropdowns(payload.factory.machines);
  twin.updateSnapshot(payload.factory);

  // Header badges
  const isNim = payload.llm_mode === 'NVIDIA_NIM';
  els.llmBadge.textContent = isNim ? `NVIDIA NIM (${payload.model_name.split('/').pop()})` : 'MODE: OFFLINE';
  els.llmBadge.className = `badge ${isNim ? 'badge-nim' : 'badge-offline'}`;
  els.tickCounter.textContent = `Tick: ${payload.factory.tick}`;
  els.btnRandom.textContent = `Random Incidents: ${payload.factory.random_incidents_enabled ? 'ON' : 'OFF'}`;

  const hasCrit = payload.factory.machines.some((m) => m.status === 'CRITICAL');
  const hasWarn = payload.factory.machines.some((m) => m.status === 'WARNING');
  els.healthBadge.textContent = hasCrit ? 'SYSTEM: CRITICAL' : hasWarn ? 'SYSTEM: WARNING' : 'SYSTEM: HEALTHY';
  els.healthBadge.className = `badge ${hasCrit ? 'badge-critical' : hasWarn ? 'badge-warning' : 'badge-healthy'}`;

  const AGENT_ROLES = {
    MonitoringAgent: 'Watches 12 machines @ 1 Hz',
    PredictiveAgent: 'Computes RUL & queries SOPs',
    DecisionAgent: 'Nemotron + YAML safety rules',
    OrchestrationAgent: 'State machine & HITL gate',
  };

  // Agent Cards
  els.agentCards.innerHTML = payload.agents
    .map(
      (a) => `
      <div class="agent-card ${a.agent_name}" title="${a.last_summary || ''}">
        <div class="agent-card-top">
          <span>${a.agent_name.replace('Agent', '')}</span>
          <span class="muted">${a.calls} calls</span>
        </div>
        <div class="agent-card-meta">${AGENT_ROLES[a.agent_name] || a.llm_mode}</div>
        <div class="agent-card-meta">Avg ${a.avg_latency_ms} ms • ${a.llm_mode}</div>
      </div>`
    )
    .join('');

  // Side panel live refresh if open
  if (!els.sidePanel.classList.contains('hidden')) {
    const m = payload.factory.machines.find((x) => x.machine_id === selectedMachineId);
    if (m) renderSidePanel(m);
  }

  // Incidents & workflow timeline
  renderIncidents(payload.active_incidents);
  refreshTelemetryChart();
}

function renderIncidents(incidents) {
  if (!incidents || incidents.length === 0) {
    els.incidentTbody.innerHTML = '<tr><td colspan="6" class="muted">No active incidents this session.</td></tr>';
    return;
  }

  els.incidentTbody.innerHTML = incidents
    .map(
      (inc) => `
      <tr>
        <td>${inc.incident_id}</td>
        <td>${inc.machine_id}</td>
        <td><span class="badge badge-${inc.severity.toLowerCase()}">${inc.severity}</span></td>
        <td>${inc.prediction ? inc.prediction.failure_mode : inc.anomaly.suspected_fault}</td>
        <td>${inc.decision ? inc.decision.primary_action.action_type : '—'}</td>
        <td><b>${inc.state}</b></td>
      </tr>`
    )
    .join('');

  // Latest incident workflow timeline
  const latest = incidents[0];
  if (latest && latest.transitions) {
    els.workflowTimeline.innerHTML = latest.transitions
      .map(
        (tr) => `
        <div class="wf-step">
          <span><b>${tr.to_state}</b> <span class="muted">by ${tr.actor}</span></span>
          <span class="muted">${new Date(tr.timestamp).toLocaleTimeString()}</span>
        </div>`
      )
      .join('');
  }

  // Approval gate modal
  const awaiting = incidents.find((i) => i.state === 'AWAITING_APPROVAL');
  if (awaiting && awaiting.decision) {
    if (currentApprovalIncidentId !== awaiting.incident_id) {
      currentApprovalIncidentId = awaiting.incident_id;
      showApprovalModal(awaiting);
    }
  } else {
    currentApprovalIncidentId = null;
    els.approvalModal.classList.add('hidden');
  }
}

function showApprovalModal(inc) {
  const act = inc.decision.primary_action;
  const mems = (inc.decision.recalled_memories || []).map((m) => `${m.incident_id} (${m.action_taken})`).join(', ') || 'None';
  const rags = (inc.decision.rag_sources || []).map((r) => r.source).slice(0, 3).join(', ') || 'None';
  const actionLabels = {
    stop_line: '🛑 Stop Production Line',
    reduce_line_speed: '🐢 Reduce Line Speed (60%)',
    create_work_order: '📋 Create CMMS Work Order',
    dispatch_robot: '🤖 Dispatch Robot FM-BOT-01',
    notify_technician: '📣 Notify Floor Technician',
  };

  els.apTitle.textContent = `${inc.incident_id} — ${inc.machine_id} (${inc.line_id})`;
  els.apBody.innerHTML = `
    <div><b>Recommended Action:</b> ${actionLabels[act.action_type] || act.action_type} <span class="muted">(Rule: ${act.rule_id})</span></div>
    <div class="impact-grid">
      <div class="impact-card"><div class="lbl">Risk Level</div><div class="val">${act.risk_level}</div></div>
      <div class="impact-card"><div class="lbl">Est. Downtime</div><div class="val">${act.estimated_downtime_min} min</div></div>
      <div class="impact-card"><div class="lbl">Est. Cost</div><div class="val">$${act.estimated_cost_usd}</div></div>
    </div>
    <div><b>Why Agents Recommend This:</b> ${inc.decision.rationale}</div>
    <div><b>Sensor Evidence:</b> ${inc.anomaly.evidence.join('; ')}</div>
    <div><b>🧠 Memory Recalled:</b> ${mems}</div>
    <div><b>📄 SOP Sources (RAG):</b> ${rags}</div>
  `;
  els.approvalModal.classList.remove('hidden');
}

function pulseBusNode(sender, topic) {
  els.lastBusTopic.textContent = `${sender} → ${topic}`;
  const node = document.getElementById(`node-${sender}`);
  if (node) {
    node.classList.add('active');
    setTimeout(() => node.classList.remove('active'), 900);
  }
  const edgeMap = {
    'anomaly.detected': 'edge-mon-pred',
    'prediction.ready': 'edge-pred-dec',
    'decision.ready': 'edge-dec-orch',
  };
  const edgeId = edgeMap[topic];
  if (edgeId) {
    const edge = document.getElementById(edgeId);
    if (edge) {
      edge.classList.add('active');
      setTimeout(() => edge.classList.remove('active'), 1100);
    }
  }
}

function appendFeedItem(envelope) {
  if (envelope.topic !== 'agent.activity') return;
  const p = envelope.payload;
  const div = document.createElement('div');
  div.className = `feed-item ${p.agent}`;
  const tags = [
    ...(p.tools_called || []).map((t) => `<span class="tag">⚙ ${t}</span>`),
    ...(p.rag_sources || []).map((r) => `<span class="tag tag-rag">📄 ${r}</span>`),
    ...(p.recalled_memories || []).map((m) => `<span class="tag tag-mem">🧠 ${m}</span>`),
  ].join('');

  div.innerHTML = `
    <div class="feed-meta">
      <b>${p.agent}</b>
      <span>${p.llm_mode} • ${p.latency_ms} ms</span>
    </div>
    <div>${p.summary}</div>
    ${tags ? `<div class="feed-tags">${tags}</div>` : ''}
  `;
  els.agentFeed.prepend(div);
  while (els.agentFeed.children.length > 30) {
    els.agentFeed.removeChild(els.agentFeed.lastChild);
  }
}

function connectWebSocket() {
  const proto = location.protocol === 'https:' ? 'wss' : 'ws';
  const ws = new WebSocket(`${proto}://${location.host}/ws`);
  ws.onopen = () => {
    els.wsBadge.textContent = 'WS: LIVE';
    els.wsBadge.className = 'badge badge-healthy';
  };
  ws.onclose = () => {
    els.wsBadge.textContent = 'WS: RECONNECTING';
    els.wsBadge.className = 'badge badge-warning';
    setTimeout(connectWebSocket, 1500);
  };
  ws.onmessage = (ev) => {
    const msg = JSON.parse(ev.data);
    if (msg.type === 'init' || msg.type === 'tick' || msg.type === 'state_update') {
      renderDashboard(msg.data);
    } else if (msg.type === 'bus_event') {
      pulseBusNode(msg.data.sender, msg.data.topic);
      appendFeedItem(msg.data);
    }
  };
}

// Button & Form Handlers
document.getElementById('sp-close').onclick = () => els.sidePanel.classList.add('hidden');
document.getElementById('qg-close').onclick = () => document.getElementById('quick-guide').classList.add('hidden');
document.getElementById('btn-reset-cam').onclick = () => twin.resetCamera();
els.machineSelect.onchange = (e) => selectMachine(e.target.value, false);

document.getElementById('btn-demo').onclick = async () => {
  await fetch('/api/demo-scenario', { method: 'POST' });
  selectMachine('CNC_01', true);
};
document.getElementById('btn-random').onclick = async () => {
  await fetch('/api/random-incidents', { method: 'POST' });
};
document.getElementById('btn-reset').onclick = async () => {
  await fetch('/api/reset', { method: 'POST' });
};
document.getElementById('btn-inject-fault').onclick = async () => {
  const machine_id = els.faultMachine.value;
  const fault_type = els.faultType.value;
  await fetch('/api/inject-fault', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ machine_id, fault_type, severity_bias: 1.4 }),
  });
  selectMachine(machine_id, true);
};
document.getElementById('btn-export-audit').onclick = async () => {
  const res = await fetch('/api/audit-export');
  const blob = new Blob([await res.text()], { type: 'application/json' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'factorymind_audit_trail.json';
  a.click();
};

async function submitApproval(decision) {
  if (!currentApprovalIncidentId) return;
  const btns = [
    document.getElementById('ap-btn-approve'),
    document.getElementById('ap-btn-modify'),
    document.getElementById('ap-btn-reject'),
  ];
  btns.forEach((b) => { if (b) b.disabled = true; });
  try {
    const payload = {
      decision,
      modified_action: decision === 'MODIFY' ? els.apModifySelect.value : null,
      notes: els.apNotes.value,
      approver: 'Floor Supervisor',
    };
    const res = await fetch(`/api/incidents/${currentApprovalIncidentId}/approve`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const err = await res.text();
      alert(`Approval failed (${res.status}): ${err}`);
      return;
    }
    currentApprovalIncidentId = null;
    els.approvalModal.classList.add('hidden');
    els.apNotes.value = '';
  } finally {
    btns.forEach((b) => { if (b) b.disabled = false; });
  }
}

document.getElementById('ap-btn-approve').onclick = () => submitApproval('APPROVE');
document.getElementById('ap-btn-modify').onclick = () => submitApproval('MODIFY');
document.getElementById('ap-btn-reject').onclick = () => submitApproval('REJECT');

initChart();
connectWebSocket();
