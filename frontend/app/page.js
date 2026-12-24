
"use client";

import { useEffect, useState } from "react";

const API_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

const navigation = [
  { name: "Overview", icon: "▦" },
  { name: "Transaction Monitoring", icon: "⇄" },
  { name: "SMS Scam Analysis", icon: "✉" },
  { name: "Fraud Alerts", icon: "⚑" },
  { name: "Investigations", icon: "⌕" },
  { name: "Customer Risk", icon: "◉" },
  { name: "Settings", icon: "⚙" },
];

const metrics = [
  { label: "Transactions Monitored", value: "8,273", note: "Synthetic evaluation dataset", icon: "⇄" },
  { label: "Fraud Cases Detected", value: "42", note: "Out of 50 simulated fraud cases", icon: "⌁" },
  { label: "Alerts Generated", value: "229", note: "During synthetic replay", icon: "⚑" },
  { label: "Detection Recall", value: "84%", note: "Synthetic dataset evaluation", icon: "↗" },
];

export default function Home() {
  const [activePage, setActivePage] = useState("Overview");
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [apiStatus, setApiStatus] = useState("checking");

  useEffect(() => {
    const controller = new AbortController();

    async function checkApi() {
      try {
        const response = await fetch(`${API_URL}/health`, {
          signal: controller.signal,
          cache: "no-store",
        });

        if (!response.ok) {
          throw new Error("API health check failed");
        }

        const data = await response.json();

        setApiStatus(data.status === "ok" ? "connected" : "offline");
      } catch (error) {
        if (error.name !== "AbortError") {
          setApiStatus("offline");
        }
      }
    }

    checkApi();

    return () => controller.abort();
  }, []);

  const apiLabel = {
    checking: "Checking API...",
    connected: "API connected",
    offline: "API offline",
  }[apiStatus];

  const statusColor = {
    checking: "#eab308",
    connected: "#22c55e",
    offline: "#ef4444",
  }[apiStatus];

  function selectPage(name) {
    setActivePage(name);
    setSidebarOpen(false);
  }

  return (
    <main className="facata-shell">
      <aside className={`sidebar ${sidebarOpen ? "sidebar-open" : ""}`}>
        <div className="brand">
          <div className="brand-symbol">F</div>
          <div>
            <h1>FACATA</h1>
            <span>FRAUD INTELLIGENCE</span>
          </div>
        </div>

        <div className="workspace-label">WORKSPACE</div>

        <nav className="navigation">
          {navigation.map((item) => (
            <button
              key={item.name}
              onClick={() => selectPage(item.name)}
              className={`nav-item ${activePage === item.name ? "nav-active" : ""}`}
            >
              <span className="nav-icon">{item.icon}</span>
              <span>{item.name}</span>
              {item.name === "Fraud Alerts" && (
                <span className="nav-count">42</span>
              )}
            </button>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <div className="system-indicator">
            <span
              className="status-dot"
              style={{ backgroundColor: statusColor }}
            ></span>
            <div>
              <strong>Prototype environment</strong>
              <small>{apiLabel}</small>
            </div>
          </div>
          <div className="sidebar-footer">FACATA © 2026</div>
        </div>
      </aside>

      {sidebarOpen && (
        <button
          className="sidebar-overlay"
          onClick={() => setSidebarOpen(false)}
          aria-label="Close navigation"
        />
      )}

      <section className="main-area">
        <header className="topbar">
          <button
            className="menu-toggle"
            onClick={() => setSidebarOpen(!sidebarOpen)}
            aria-label="Toggle navigation"
          >
            ☰
          </button>

          <div className="breadcrumb">
            <span>Workspace</span>
            <span className="breadcrumb-divider">/</span>
            <strong>{activePage}</strong>
          </div>

          <div className="topbar-right">
            <div className="environment-tag">
              <span
                className="status-dot"
                style={{ backgroundColor: statusColor }}
              ></span>
              {apiLabel}
            </div>
            <div className="user-avatar">F</div>
          </div>
        </header>

        <div className="dashboard-content">
          {activePage === "Overview" ? (
            <>
              <div className="page-heading">
                <div>
                  <div className="eyebrow">FINANCIAL SECURITY PLATFORM</div>
                  <h2>Fraud Intelligence Overview</h2>
                  <p>
                    Monitor suspicious financial activity and emerging fraud
                    patterns across connected institutions.
                  </p>
                </div>
                <div className="date-display">ESWATINI · DEVELOPMENT</div>
              </div>

              <div className="notice-banner">
                <span className="notice-icon">i</span>
                <div>
                  <strong>Prototype demonstration</strong>
                  <p>
                    The evaluation figures below come from a synthetic
                    transaction dataset, not live financial institutions.
                  </p>
                </div>
              </div>

              <section className="metrics-grid">
                {metrics.map((metric) => (
                  <article className="metric-card" key={metric.label}>
                    <div className="metric-top">
                      <span>{metric.label}</span>
                      <span className="metric-icon">{metric.icon}</span>
                    </div>
                    <div className="metric-value">{metric.value}</div>
                    <div className="metric-note">{metric.note}</div>
                  </article>
                ))}
              </section>

              <section className="content-grid">
                <article className="panel map-panel">
                  <div className="panel-heading">
                    <div>
                      <div className="eyebrow">GEOGRAPHIC INTELLIGENCE</div>
                      <h3>Eswatini Fraud Intelligence Map</h3>
                    </div>
                    <span className="coming-tag">MAP INTEGRATION PENDING</span>
                  </div>

                  <div className="map-placeholder">
                    <div className="map-placeholder-content">
                      <div className="map-symbol">⌖</div>
                      <h4>Regional monitoring layer</h4>
                      <p>
                        Eswatini administrative boundaries and verified
                        regional fraud events will appear here.
                      </p>
                      <span>Awaiting location-tagged transaction data</span>
                    </div>
                  </div>

                  <div className="region-list">
                    {["Hhohho", "Manzini", "Lubombo", "Shiselweni"].map(
                      (region) => (
                        <span className="region-chip" key={region}>
                          {region}
                        </span>
                      )
                    )}
                  </div>
                </article>

                <article className="panel alerts-panel">
                  <div className="panel-heading">
                    <div>
                      <div className="eyebrow">RISK MONITORING</div>
                      <h3>Detection Summary</h3>
                    </div>
                    <span className="panel-icon">⌁</span>
                  </div>

                  <div className="summary-row">
                    <div>
                      <span className="summary-label">Fraud cases detected</span>
                      <strong>42 / 50</strong>
                    </div>
                    <span className="risk-pill high">84% recall</span>
                  </div>

                  <div className="progress-track">
                    <div className="progress-fill" style={{ width: "84%" }}></div>
                  </div>

                  <div className="summary-row">
                    <div>
                      <span className="summary-label">Transactions flagged</span>
                      <strong>229</strong>
                    </div>
                    <span className="risk-pill medium">2.77%</span>
                  </div>

                  <div className="summary-row">
                    <div>
                      <span className="summary-label">False-positive rate</span>
                      <strong>2.27%</strong>
                    </div>
                    <span className="risk-pill neutral">Synthetic test</span>
                  </div>

                  <div className="panel-footnote">
                    Results are from the current rule-based scoring engine
                    evaluation. They are not production performance figures.
                  </div>
                </article>
              </section>

              <section className="panel activity-panel">
                <div className="panel-heading">
                  <div>
                    <div className="eyebrow">PLATFORM MODULES</div>
                    <h3>Fraud Monitoring Capabilities</h3>
                  </div>
                </div>

                <div className="module-grid">
                  <button onClick={() => selectPage("Transaction Monitoring")}>
                    <span className="module-icon">⇄</span>
                    <strong>Transaction Monitoring</strong>
                    <small>Behavioural transaction scoring</small>
                    <span className="module-arrow">→</span>
                  </button>

                  <button onClick={() => selectPage("SMS Scam Analysis")}>
                    <span className="module-icon">✉</span>
                    <strong>SMS Scam Analysis</strong>
                    <small>Rule-based suspicious message analysis</small>
                    <span className="module-arrow">→</span>
                  </button>

                  <button onClick={() => selectPage("Fraud Alerts")}>
                    <span className="module-icon">⚑</span>
                    <strong>Fraud Alerts</strong>
                    <small>Review and prioritise flagged activity</small>
                    <span className="module-arrow">→</span>
                  </button>
                </div>
              </section>
            </>
          ) : (
            <section className="section-placeholder">
              <div className="eyebrow">FACATA WORKSPACE</div>
              <div className="section-placeholder-icon">
                {navigation.find((item) => item.name === activePage)?.icon}
              </div>
              <h2>{activePage}</h2>
              <p>
                This module is part of the Facata platform structure.
                Its functionality will be developed and connected to the
                backend in the next implementation stages.
              </p>
              <button
                className="back-button"
                onClick={() => selectPage("Overview")}
              >
                ← Back to Overview
              </button>
            </section>
          )}

          <footer className="dashboard-footer">
            <span>FACATA FINANCIAL FRAUD INTELLIGENCE</span>
            <span>Independent prototype · Eswatini</span>
          </footer>
        </div>
      </section>
    </main>
  );
}
