import { Fragment, useEffect, useMemo, useState } from "react";
import {
  createPatient,
  currentUser,
  downloadCsv,
  getPatient,
  health,
  listPatients,
  logout,
  predictVisit1,
  predictVisitN,
} from "../api/client";

/* ----- Icons ----- */
const Icon = ({ children, size = 18 }) => (
  <svg
    width={size}
    height={size}
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    strokeWidth="2"
    strokeLinecap="round"
    strokeLinejoin="round"
    aria-hidden
  >
    {children}
  </svg>
);

const I = {
  workflow: (
    <Icon>
      <path d="M12 2v4" />
      <path d="m16.2 7.8 2.9-2.9" />
      <path d="M18 12h4" />
      <path d="m16.2 16.2 2.9 2.9" />
      <path d="M12 18v4" />
      <path d="m4.9 19.1 2.9-2.9" />
      <path d="M2 12h4" />
      <path d="m4.9 4.9 2.9 2.9" />
    </Icon>
  ),
  history: (
    <Icon>
      <path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8" />
      <path d="M3 3v5h5" />
      <path d="M12 7v5l4 2" />
    </Icon>
  ),
  settings: (
    <Icon>
      <path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z" />
      <circle cx="12" cy="12" r="3" />
    </Icon>
  ),
  logout: (
    <Icon>
      <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" />
      <polyline points="16 17 21 12 16 7" />
      <line x1="21" x2="9" y1="12" y2="12" />
    </Icon>
  ),
  menu: (
    <Icon>
      <line x1="4" x2="20" y1="12" y2="12" />
      <line x1="4" x2="20" y1="6" y2="6" />
      <line x1="4" x2="20" y1="18" y2="18" />
    </Icon>
  ),
  panelLeft: (
    <Icon>
      <rect width="18" height="18" x="3" y="3" rx="2" />
      <path d="M9 3v18" />
    </Icon>
  ),
  chevronLeft: (
    <Icon size={16}>
      <path d="m15 18-6-6 6-6" />
    </Icon>
  ),
  chevronRight: (
    <Icon size={16}>
      <path d="m9 18 6-6-6-6" />
    </Icon>
  ),
  check: (
    <Icon size={16}>
      <path d="M20 6 9 17l-5-5" />
    </Icon>
  ),
  spark: (
    <Icon>
      <path d="M9.937 15.5A2 2 0 0 0 8.5 14.063l-6.135-1.582a.5.5 0 0 1 0-.962L8.5 9.936A2 2 0 0 0 9.937 8.5l1.582-6.135a.5.5 0 0 1 .963 0L14.063 8.5A2 2 0 0 0 15.5 9.937l6.135 1.581a.5.5 0 0 1 0 .964L15.5 14.063a2 2 0 0 0-1.437 1.437l-1.582 6.135a.5.5 0 0 1-.963 0z" />
    </Icon>
  ),
  heart: (
    <Icon size={20}>
      <path d="M19 14c1.49-1.46 3-3.21 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.76 0-3 .5-4.5 2-1.5-1.5-2.74-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4.05 3 5.5l7 7Z" />
    </Icon>
  ),
};

const NAV = [
  { id: "workflow", label: "Care workflow", icon: I.workflow },
  { id: "history", label: "History & export", icon: I.history },
  { id: "settings", label: "Settings", icon: I.settings },
];

const STEPS = [
  { id: 1, label: "Patient", hint: "Welcome & select" },
  { id: 2, label: "Visit", hint: "Today's care" },
  { id: 3, label: "Plan", hint: "Dose guidance" },
];

function folText(sizes = [], counts = []) {
  return sizes.map((s, i) => `${s}(${counts[i] ?? 1})`).join(", ");
}

function parseFollicleChips(text) {
  if (!text?.trim()) return [];
  return text
    .split(",")
    .map((p) => p.trim())
    .filter(Boolean);
}

function historyRows(history) {
  if (!history) return [];
  return Object.keys(history)
    .filter((k) => k.startsWith("visit"))
    .sort((a, b) => Number(a.replace("visit", "")) - Number(b.replace("visit", "")))
    .map((k) => {
      const v = history[k] || {};
      const marker = v.amh_or_afc || {};
      return {
        key: k,
        label: `Visit ${k.replace("visit", "")}`,
        age: v.age,
        bmi: v.bmi,
        amh: marker.AMH,
        afc: marker.AFC,
        left: folText(v.left_sizes, v.left_counts) || "—",
        right: folText(v.right_sizes, v.right_counts) || "—",
        dose_rFSH: v.dose_rFSH,
        dose_HMG: v.dose_HMG,
        duration: v.duration,
      };
    });
}

function Stepper({ step, onStep, canGo }) {
  return (
    <div className="flow-stepper" role="navigation" aria-label="Workflow steps">
      {STEPS.map((s, idx) => {
        const done = step > s.id;
        const current = step === s.id;
        const enabled = canGo(s.id);
        return (
          <Fragment key={s.id}>
            {idx > 0 && <div className={`flow-connector ${step > s.id - 1 ? "done" : ""}`} />}
            <button
              type="button"
              className={`flow-step ${done ? "done" : ""} ${current ? "current" : ""}`}
              disabled={!enabled}
              onClick={() => enabled && onStep(s.id)}
            >
              <span className="flow-step-num">{done ? I.check : s.id}</span>
              <span className="flow-step-meta">
                <strong>{s.label}</strong>
                <span>{s.hint}</span>
              </span>
            </button>
          </Fragment>
        );
      })}
    </div>
  );
}

function VisitTimeline({ visit, history }) {
  const completed = Object.keys(history || {})
    .filter((k) => k.startsWith("visit"))
    .map((k) => Number(k.replace("visit", "")));
  const steps = [1, 2, 3, 4, 5].map((n) => ({ n, label: `V${n}` }));
  steps.push({ n: "trigger", label: "Trigger" });

  return (
    <div className="visit-timeline" role="list" aria-label="Visit timeline">
      {steps.map((s, idx) => {
        const isTrigger = s.n === "trigger";
        const done = !isTrigger && completed.includes(s.n);
        const current = !isTrigger && visit === s.n;
        return (
          <div
            key={String(s.n)}
            className={`timeline-step ${done ? "done" : ""} ${current ? "current" : ""}`}
            role="listitem"
          >
            {idx > 0 && <div className="timeline-connector" />}
            <div className={`timeline-node ${done ? "done" : ""} ${current ? "current" : ""}`}>
              <div className="timeline-dot">{isTrigger ? "T" : s.n}</div>
              <span className="timeline-label">{s.label}</span>
            </div>
          </div>
        );
      })}
    </div>
  );
}

function FollicleGrowthViz({ projection }) {
  if (!projection) return null;
  if (!projection.left?.length && !projection.right?.length) {
    if (!projection.left_text && !projection.right_text) return null;
    return (
      <div className="card">
        <div className="card-title" style={{ marginBottom: 12 }}>
          Projected follicular growth
        </div>
        <p className="muted" style={{ marginBottom: 12 }}>
          Growth model: 1 mm/day until 12 mm, then 2 mm/day.
        </p>
        <div className="result-message">
          {[projection.left_text, projection.right_text].filter(Boolean).join("\n")}
        </div>
      </div>
    );
  }

  const maxMm = Math.max(
    20,
    ...[...(projection.left || []), ...(projection.right || [])].flatMap((g) => [
      g.size || 0,
      g.projected || 0,
    ])
  );

  function Panel({ title, groups }) {
    if (!groups?.length) {
      return (
        <div className="ovary-panel">
          <h4>{title}</h4>
          <p className="muted">No follicle groups</p>
        </div>
      );
    }
    return (
      <div className="ovary-panel">
        <h4>{title}</h4>
        <div className="follicle-bars">
          {groups.map((g, i) => {
            const actualPct = Math.min(100, ((g.size || 0) / maxMm) * 100);
            const projPct = Math.min(100, ((g.projected || g.size || 0) / maxMm) * 100);
            return (
              <div key={i} className="follicle-row">
                <span className="size-label">
                  {g.size}→{g.projected} mm
                </span>
                <div className="bar-track">
                  <div className="bar-projected" style={{ width: `${projPct}%` }} />
                  <div className="bar-actual" style={{ width: `${actualPct}%` }} />
                  <span className="bar-count">×{g.count}</span>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    );
  }

  return (
    <div className="card">
      <div className="card-header">
        <div>
          <div className="card-title">Follicular growth</div>
          <div className="card-subtitle">
            Solid = current · Hatched = projected
          </div>
        </div>
      </div>
      <div className="follicle-viz">
        <Panel title="Left ovary" groups={projection.left} />
        <Panel title="Right ovary" groups={projection.right} />
      </div>
      <div className="legend-row">
        <span className="legend-item">
          <span className="legend-swatch actual" /> Current
        </span>
        <span className="legend-item">
          <span className="legend-swatch projected" /> Projected
        </span>
      </div>
    </div>
  );
}

function HistoryTable({ history }) {
  const rows = useMemo(() => historyRows(history), [history]);
  const [open, setOpen] = useState(null);

  if (!rows.length) {
    return (
      <div className="empty-state">
        <strong>No visit history yet</strong>
        Complete a prediction in the dose workflow to populate records.
      </div>
    );
  }

  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Visit</th>
            <th>Age</th>
            <th>BMI</th>
            <th>AMH</th>
            <th>AFC</th>
            <th>rFSH</th>
            <th>HMG</th>
            <th>Days</th>
            <th>Status</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <Fragment key={r.key}>
              <tr className="expandable" onClick={() => setOpen(open === r.key ? null : r.key)}>
                <td>
                  <strong>{r.label}</strong>
                </td>
                <td>{r.age ?? "—"}</td>
                <td>{r.bmi ?? "—"}</td>
                <td>{r.amh ?? "—"}</td>
                <td>{r.afc ?? "—"}</td>
                <td>{r.dose_rFSH ?? "—"}</td>
                <td>{r.dose_HMG ?? "—"}</td>
                <td>{r.duration ?? "—"}</td>
                <td>
                  <span className="chip ok">Recorded</span>
                </td>
              </tr>
              {open === r.key && (
                <tr>
                  <td colSpan={9}>
                    <div className="history-detail">
                      <div className="history-detail-grid">
                        <div>
                          <strong>Left ovary</strong>
                          <div className="muted" style={{ marginTop: 4 }}>
                            {r.left}
                          </div>
                        </div>
                        <div>
                          <strong>Right ovary</strong>
                          <div className="muted" style={{ marginTop: 4 }}>
                            {r.right}
                          </div>
                        </div>
                      </div>
                    </div>
                  </td>
                </tr>
              )}
            </Fragment>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function Dashboard({ onLogout }) {
  const username = currentUser();
  const [view, setView] = useState("workflow");
  const [step, setStep] = useState(1);
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  const [pidInput, setPidInput] = useState("");
  const [patientId, setPatientId] = useState("");
  const [history, setHistory] = useState({});
  const [ids, setIds] = useState([]);
  const [visit, setVisit] = useState(1);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [modelStatus, setModelStatus] = useState(null);
  const [result, setResult] = useState(null);

  const [age, setAge] = useState(30);
  const [bmi, setBmi] = useState(25);
  const [marker, setMarker] = useState("Both");
  const [amh, setAmh] = useState(0);
  const [afc, setAfc] = useState(0);
  const [leftText, setLeftText] = useState("");
  const [rightText, setRightText] = useState("");

  useEffect(() => {
    listPatients()
      .then((d) => setIds(d.patient_ids || []))
      .catch(() => {});
    health()
      .then(setModelStatus)
      .catch(() => {});
  }, []);

  function applyLoaded(data, msg) {
    setPatientId(data.patient_id);
    setPidInput(data.patient_id);
    setHistory(data.history || {});
    setVisit(data.current_visit || 1);
    setResult(null);
    setNotice(msg);
    const v1 = (data.history || {}).visit1;
    if (v1) {
      setAge(v1.age ?? 30);
      setBmi(v1.bmi ?? 25);
    }
    setIds((prev) => (prev.includes(data.patient_id) ? prev : [...prev, data.patient_id]));
  }

  async function onNewPatient() {
    setError("");
    try {
      const data = await createPatient(pidInput.trim());
      applyLoaded(data, `New patient started: ${data.patient_id}`);
      setVisit(1);
      setHistory({});
      setAge(30);
      setBmi(25);
      setLeftText("");
      setRightText("");
      setStep(2);
      setView("workflow");
    } catch (e) {
      setError(e.message);
    }
  }

  async function onLoadPatient(idOverride) {
    setError("");
    const id = (idOverride ?? pidInput).trim();
    if (!id) {
      setError("Enter a Patient ID to load.");
      return;
    }
    try {
      const data = await getPatient(id);
      applyLoaded(data, `Loaded ${data.patient_id}. Next visit: ${data.current_visit}`);
      setStep(2);
      setView("workflow");
    } catch (e) {
      setError(e.message);
    }
  }

  async function generate() {
    if (!patientId && visit !== 1) {
      setError("No patient selected. Complete Step 1 first.");
      setStep(1);
      return;
    }
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const payload = {
        patient_id: patientId || pidInput.trim() || null,
        age: Number(age),
        bmi: Number(bmi),
        marker_choice: marker,
        amh: marker === "AMH only" || marker === "Both" ? Number(amh) : null,
        afc: marker === "AFC only" || marker === "Both" ? Number(afc) : null,
        left_text: leftText,
        right_text: rightText,
      };
      const data =
        visit === 1
          ? await predictVisit1(payload)
          : await predictVisitN({ ...payload, patient_id: patientId, visit_number: visit });
      applyLoaded(data, "Prediction generated.");
      setResult(data);
      setVisit(data.current_visit || visit);
      setStep(3);
      setView("workflow");
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  function downloadJson() {
    const blob = new Blob([JSON.stringify(history, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${patientId}_history.json`;
    a.click();
    URL.revokeObjectURL(url);
  }

  const prevKey = `visit${visit - 1}`;
  const prevVisit = history[prevKey] || history.visit1 || {};
  const rows = historyRows(history);
  const extracted = result?.extracted || {};
  const modelsReady = modelStatus?.visit1_loaded && modelStatus?.visitn_loaded;
  const initials = (username || "U").slice(0, 2).toUpperCase();
  const leftChips = parseFollicleChips(leftText);
  const rightChips = parseFollicleChips(rightText);

  function canGoStep(n) {
    if (n === 1) return true;
    if (n === 2) return Boolean(patientId) || visit === 1;
    if (n === 3) return Boolean(result);
    return false;
  }

  function go(id) {
    setView(id);
    setMobileOpen(false);
  }

  const crumb =
    view === "workflow"
      ? `Step ${step} · ${STEPS[step - 1].label}`
      : view === "history"
        ? "History & export"
        : "Settings";

  /* ----- Step 1: Patient ----- */
  function StepPatient() {
    return (
      <div className="section-stack">
        <div className="page-header">
          <h1>Step 1 — Welcome your patient</h1>
          <p>Start a new journey or open an existing patient record with care.</p>
        </div>

        <div className="card">
          <div className="card-title" style={{ marginBottom: 16 }}>
            Patient ID
          </div>
          <div className="field">
            <label>ID (leave empty to auto-create)</label>
            <input
              value={pidInput}
              onChange={(e) => setPidInput(e.target.value)}
              list="pid-list"
              placeholder="e.g. P-10021"
            />
            <datalist id="pid-list">
              {ids.map((id) => (
                <option key={id} value={id} />
              ))}
            </datalist>
          </div>
          <div className="row" style={{ maxWidth: 440 }}>
            <button type="button" className="primary" onClick={onNewPatient}>
              New patient (Visit 1)
            </button>
            <button type="button" onClick={() => onLoadPatient()}>
              Load existing
            </button>
          </div>
        </div>

        {ids.length > 0 && (
          <div className="card">
            <div className="card-title" style={{ marginBottom: 12 }}>
              Recent patients ({ids.length})
            </div>
            <div className="patient-list">
              {ids.slice(0, 8).map((id) => (
                <button
                  key={id}
                  type="button"
                  className={`patient-row ${id === patientId ? "active" : ""}`}
                  onClick={() => {
                    setPidInput(id);
                    onLoadPatient(id);
                  }}
                >
                  <strong>{id}</strong>
                  <span className={`chip ${id === patientId ? "teal" : ""}`}>
                    {id === patientId ? "Current" : "Load"}
                  </span>
                </button>
              ))}
            </div>
          </div>
        )}

        {patientId && (
          <div className="flow-actions">
            <div className="muted">
              Selected: <strong>{patientId}</strong>
            </div>
            <button type="button" className="primary" onClick={() => setStep(2)}>
              Continue to Visit {I.chevronRight}
            </button>
          </div>
        )}
      </div>
    );
  }

  /* ----- Step 2: Visit inputs ----- */
  function StepVisit() {
    return (
      <div className="section-stack">
        <div className="page-header page-header-row">
          <div>
            <h1>Step 2 — Today&apos;s visit</h1>
            <p>Gentle clinical inputs for this scan — then we&apos;ll prepare a thoughtful dose plan.</p>
          </div>
          {patientId && <span className="chip teal">{patientId}</span>}
        </div>

        {!patientId && visit !== 1 ? (
          <div className="card">
            <div className="empty-state">
              <strong>Select a patient first</strong>
              <div style={{ marginTop: 16 }}>
                <button type="button" className="primary" onClick={() => setStep(1)}>
                  Back to Patient
                </button>
              </div>
            </div>
          </div>
        ) : (
          <>
            <div className="grid-4">
              <div className="metric-card">
                <div className="metric-label">Patient</div>
                <div className="metric-value" style={{ fontSize: 16 }}>
                  {patientId || "New"}
                </div>
              </div>
              <div className="metric-card">
                <div className="metric-label">Age / BMI</div>
                <div className="metric-value" style={{ fontSize: 18 }}>
                  {age} / {bmi}
                </div>
              </div>
              <div className="metric-card">
                <div className="metric-label">AMH / AFC</div>
                <div className="metric-value" style={{ fontSize: 18 }}>
                  {marker === "None" ? "—" : `${amh || "—"} / ${afc || "—"}`}
                </div>
              </div>
              <div className="metric-card">
                <div className="metric-label">Visit</div>
                <div className="metric-value">{visit}</div>
              </div>
            </div>

            <div className="card">
              <div className="card-title" style={{ marginBottom: 12 }}>
                Cycle timeline
              </div>
              <VisitTimeline visit={visit} history={history} />
            </div>

            <div className="card">
              <div className="card-header">
                <div>
                  <div className="card-title">
                    {visit === 1 ? "Visit 1 — New patient" : `Visit ${visit}`}
                  </div>
                  <div className="card-subtitle">Choose visit number for this prediction</div>
                </div>
                <div className="field" style={{ marginBottom: 0, minWidth: 120 }}>
                  <label>Visit</label>
                  <select
                    value={visit}
                    onChange={(e) => {
                      setVisit(Number(e.target.value));
                      setResult(null);
                    }}
                  >
                    {Array.from({ length: 9 }, (_, i) => i + 1).map((n) => (
                      <option key={n} value={n}>
                        {n}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              {visit > 1 && !history.visit1 && (
                <div className="banner err">No history found. Complete Visit 1 first.</div>
              )}

              {visit > 1 && history.visit1 && (
                <div className="banner info">
                  <div>
                    <strong>Previous ({prevKey})</strong>
                    <div style={{ marginTop: 4 }}>
                      Left: {folText(prevVisit.left_sizes, prevVisit.left_counts) || "—"} · Right:{" "}
                      {folText(prevVisit.right_sizes, prevVisit.right_counts) || "—"}
                      <br />
                      Last dose: rFSH {prevVisit.dose_rFSH ?? "—"} / HMG {prevVisit.dose_HMG ?? "—"}
                    </div>
                  </div>
                </div>
              )}
            </div>

            <div className="grid-2">
              <div className="card">
                <div className="card-title" style={{ marginBottom: 16 }}>
                  Patient information
                </div>
                <div className="field">
                  <label>Age</label>
                  <input
                    type="number"
                    min={18}
                    max={60}
                    value={age}
                    onChange={(e) => setAge(e.target.value)}
                  />
                </div>
                <div className="field" style={{ marginBottom: 0 }}>
                  <label>BMI</label>
                  <input
                    type="number"
                    min={15}
                    max={50}
                    step={0.1}
                    value={bmi}
                    onChange={(e) => setBmi(e.target.value)}
                  />
                </div>
              </div>

              <div className="card">
                <div className="card-title" style={{ marginBottom: 16 }}>
                  Ovarian reserve
                </div>
                <label>Markers available</label>
                <div className="segmented" style={{ marginBottom: 16, width: "100%" }}>
                  {["AMH only", "AFC only", "Both", "None"].map((opt) => (
                    <button
                      key={opt}
                      type="button"
                      className={marker === opt ? "active" : ""}
                      onClick={() => setMarker(opt)}
                    >
                      {opt}
                    </button>
                  ))}
                </div>
                {(marker === "AMH only" || marker === "Both") && (
                  <div className="field">
                    <label>AMH (ng/mL)</label>
                    <input
                      type="number"
                      min={0}
                      max={20}
                      step={0.1}
                      value={amh}
                      onChange={(e) => setAmh(e.target.value)}
                    />
                  </div>
                )}
                {(marker === "AFC only" || marker === "Both") && (
                  <div className="field" style={{ marginBottom: 0 }}>
                    <label>AFC (count)</label>
                    <input
                      type="number"
                      min={0}
                      max={200}
                      value={afc}
                      onChange={(e) => setAfc(e.target.value)}
                    />
                  </div>
                )}
                {marker === "None" && (
                  <p className="muted">No ovarian reserve markers for this visit.</p>
                )}
              </div>
            </div>

            <div className="card">
              <div className="card-title" style={{ marginBottom: 8 }}>
                Follicle measurements
              </div>
              <p className="follicle-hint">
                Enter as <span className="code-inline">size(count)</span> pairs — e.g.{" "}
                <span className="code-inline">3(2), 4(3), 5(1)</span>
              </p>
              <div className="grid-2">
                <div className="field" style={{ marginBottom: 0 }}>
                  <label>Left ovary</label>
                  <textarea
                    value={leftText}
                    onChange={(e) => setLeftText(e.target.value)}
                    placeholder="e.g. 3(2), 4(3), 5(1)"
                  />
                  <div className="follicle-preview">
                    {leftChips.map((c) => (
                      <span key={c} className="chip teal">
                        {c}
                      </span>
                    ))}
                  </div>
                </div>
                <div className="field" style={{ marginBottom: 0 }}>
                  <label>Right ovary</label>
                  <textarea
                    value={rightText}
                    onChange={(e) => setRightText(e.target.value)}
                    placeholder="e.g. 4(1), 5(2)"
                  />
                  <div className="follicle-preview">
                    {rightChips.map((c) => (
                      <span key={c} className="chip teal">
                        {c}
                      </span>
                    ))}
                  </div>
                </div>
              </div>
            </div>

            <div className="flow-actions">
              <button type="button" onClick={() => setStep(1)}>
                {I.chevronLeft} Back
              </button>
              <button
                type="button"
                className="primary"
                onClick={generate}
                disabled={busy || (visit > 1 && !history.visit1)}
              >
                {busy ? (
                  <>
                    <span className="spinner" />
                    Generating…
                  </>
                ) : (
                  <>
                    {I.spark} Generate prediction
                  </>
                )}
              </button>
            </div>
          </>
        )}
      </div>
    );
  }

  /* ----- Step 3: Prediction ----- */
  function StepPrediction() {
    if (!result) {
      return (
        <div className="section-stack">
          <div className="page-header">
            <h1>Step 3 — Care recommendation</h1>
            <p>Your dose plan will appear here after you generate from today&apos;s visit.</p>
          </div>
          <div className="card">
            <div className="empty-state">
              <strong>No prediction yet</strong>
              Complete Step 2 and generate a prediction.
              <div style={{ marginTop: 16 }}>
                <button type="button" className="primary" onClick={() => setStep(2)}>
                  Go to Visit
                </button>
              </div>
            </div>
          </div>
        </div>
      );
    }

    return (
      <div className="section-stack">
        <div className="page-header page-header-row">
          <div>
            <h1>Step 3 — Care recommendation</h1>
            <p>A clear, calm dose plan for this stage of the cycle.</p>
          </div>
          {patientId && <span className="chip teal">{patientId}</span>}
        </div>

        <div className="result-hero">
          <div className="result-hero-title">
            <span className="chip ok">
              {I.check} Clinical recommendation
            </span>
            {result.model_used && <span className="chip">Model: {result.model_used}</span>}
          </div>
          <h2 style={{ marginBottom: 16 }}>Recommended stimulation</h2>
          <div className="dose-grid">
            <div className="dose-card">
              <div className="dose-label">rFSH</div>
              <div className="dose-value">{extracted.rFSH ?? "—"}</div>
              <div className="dose-unit">IU/day</div>
            </div>
            <div className="dose-card">
              <div className="dose-label">HMG</div>
              <div className="dose-value">{extracted.HMG ?? "—"}</div>
              <div className="dose-unit">IU/day</div>
            </div>
            <div className="dose-card">
              <div className="dose-label">Duration</div>
              <div className="dose-value">{extracted.duration ?? "—"}</div>
              <div className="dose-unit">days</div>
            </div>
            <div className="dose-card">
              <div className="dose-label">Next scan</div>
              <div className="dose-value" style={{ fontSize: 20 }}>
                {extracted.duration != null ? `After ${extracted.duration} days` : "—"}
              </div>
            </div>
          </div>
          {result.message && <div className="result-message">{result.message}</div>}
        </div>

        <FollicleGrowthViz projection={result.projection} />

        {result.projection?.early_scan_flag && (
          <div className="banner info">
            Early scan: follicles expected to exceed 12 mm before next scan.
            {result.projection.day_when_first_cross_12
              ? ` Consider an earlier scan (after ${result.projection.day_when_first_cross_12} days).`
              : " Consider an earlier scan."}
          </div>
        )}
        {visit >= 2 && result.projection?.trigger_day && (
          <div className="banner warn">
            Trigger recommendation: at least 80% of follicles expected to exceed 16 mm after{" "}
            {result.projection.trigger_day} day. Consider trigger on that day (confirm clinically).
          </div>
        )}

        <div className="flow-actions">
          <button type="button" onClick={() => setStep(2)}>
            {I.chevronLeft} Edit visit
          </button>
          <div className="row" style={{ flex: "0 0 auto", gap: 8 }}>
            <button type="button" onClick={() => go("history")}>
              History & export
            </button>
            <button
              type="button"
              className="primary"
              onClick={() => {
                setResult(null);
                setLeftText("");
                setRightText("");
                setStep(2);
              }}
            >
              Next visit
            </button>
          </div>
        </div>
      </div>
    );
  }

  function renderMain() {
    if (view === "history") {
      return (
        <div className="section-stack">
          <div className="page-header">
            <h1>History & export</h1>
            <p>Visit records and downloads for the current patient.</p>
          </div>
          {patientId && (
            <div className="card">
              <div className="card-title" style={{ marginBottom: 12 }}>
                {patientId} — timeline
              </div>
              <VisitTimeline visit={visit} history={history} />
            </div>
          )}
          <div className="export-grid">
            <div className="export-card">
              <h3>JSON</h3>
              <p>Full visit history as structured JSON.</p>
              <button
                type="button"
                className="primary"
                disabled={!patientId || rows.length === 0}
                onClick={downloadJson}
              >
                Download JSON
              </button>
            </div>
            <div className="export-card">
              <h3>CSV</h3>
              <p>Tabular export for spreadsheets.</p>
              <button
                type="button"
                className="primary"
                disabled={!patientId || rows.length === 0}
                onClick={() => downloadCsv(patientId)}
              >
                Download CSV
              </button>
            </div>
          </div>
          <div className="card">
            <div className="card-title" style={{ marginBottom: 16 }}>
              Visit records
            </div>
            <HistoryTable history={history} />
          </div>
          <div className="flow-actions">
            <button type="button" className="primary" onClick={() => go("workflow")}>
              Back to workflow
            </button>
          </div>
        </div>
      );
    }

    if (view === "settings") {
      return (
        <div className="section-stack">
          <div className="page-header">
            <h1>Settings</h1>
            <p>Session and model status.</p>
          </div>
          <div className="settings-list">
            <div className="settings-row">
              <div>
                <strong>Signed in as</strong>
                <span>{username}</span>
              </div>
              <span className="chip teal">Active</span>
            </div>
            <div className="settings-row">
              <div>
                <strong>Visit-1 model</strong>
                <span>{modelStatus?.visit1_loaded ? "Loaded" : "Mock fallback"}</span>
              </div>
              <span className={`chip ${modelStatus?.visit1_loaded ? "ok" : "warn"}`}>
                {modelStatus?.visit1_loaded ? "Ready" : "Fallback"}
              </span>
            </div>
            <div className="settings-row">
              <div>
                <strong>Visit-N model</strong>
                <span>{modelStatus?.visitn_loaded ? "Loaded" : "Mock fallback"}</span>
              </div>
              <span className={`chip ${modelStatus?.visitn_loaded ? "ok" : "warn"}`}>
                {modelStatus?.visitn_loaded ? "Ready" : "Fallback"}
              </span>
            </div>
          </div>
        </div>
      );
    }

    /* workflow */
    return (
      <>
        <Stepper step={step} onStep={setStep} canGo={canGoStep} />
        {step === 1 && <StepPatient />}
        {step === 2 && <StepVisit />}
        {step === 3 && <StepPrediction />}
      </>
    );
  }

  return (
    <div className={`app-shell ${collapsed ? "sidebar-collapsed" : ""}`}>
      {mobileOpen && (
        <div className="sidebar-backdrop" onClick={() => setMobileOpen(false)} aria-hidden />
      )}

      <aside className={`sidebar ${mobileOpen ? "open" : ""} ${collapsed ? "collapsed" : ""}`}>
        <div className="sidebar-brand">
          <div className="brand-mark">{I.heart}</div>
          {!collapsed && (
            <div className="brand-text">
              <strong>IVF Intelligence</strong>
              <span>Gentle dose care</span>
            </div>
          )}
        </div>
        <button
          type="button"
          className="sidebar-collapse-btn"
          title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          onClick={() => setCollapsed((c) => !c)}
        >
          {I.panelLeft}
        </button>

        <nav className="nav-list" aria-label="Main">
          {NAV.map((item) => (
            <button
              key={item.id}
              type="button"
              className={`nav-item ${view === item.id ? "active" : ""}`}
              onClick={() => go(item.id)}
              title={item.label}
            >
              {item.icon}
              {!collapsed && <span>{item.label}</span>}
            </button>
          ))}
        </nav>

        <div className="sidebar-footer">
          {!collapsed && (
            <div className="sidebar-user">
              <div className="user-avatar">{initials}</div>
              <div className="user-meta">
                <strong>{username}</strong>
                <span>Clinician</span>
              </div>
            </div>
          )}
          <button
            type="button"
            className="nav-item"
            title="Logout"
            onClick={() => {
              logout();
              onLogout();
            }}
          >
            {I.logout}
            {!collapsed && <span>Logout</span>}
          </button>
        </div>
      </aside>

      <div className="app-main">
        <header className="topbar">
          <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
            <button
              type="button"
              className="menu-toggle"
              aria-label="Open menu"
              onClick={() => setMobileOpen(true)}
            >
              {I.menu}
            </button>
            <nav className="breadcrumbs" aria-label="Breadcrumb">
              <span>IVF Intelligence</span>
              <span className="crumb-sep">/</span>
              <span className="crumb-current">{crumb}</span>
              {patientId && (
                <>
                  <span className="crumb-sep">/</span>
                  <span>{patientId}</span>
                </>
              )}
            </nav>
          </div>
          <div className="topbar-actions">
            <span className="status-pill">
              <span className={`status-dot ${modelsReady ? "ok" : "warn"}`} />
              {modelsReady ? "Models ready" : "Models partial"}
            </span>
          </div>
        </header>

        <main className="content">
          <div className="content-inner">
            {notice && <div className="banner ok">{notice}</div>}
            {error && <div className="banner err">{error}</div>}
            {renderMain()}
          </div>
        </main>
      </div>
    </div>
  );
}
