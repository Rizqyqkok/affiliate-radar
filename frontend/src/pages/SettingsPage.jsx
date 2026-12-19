import { useCallback, useState } from "react";
import { Link } from "react-router-dom";
import { CheckCircle2, ExternalLink, KeyRound, RefreshCw, ShieldAlert } from "lucide-react";

import BookmarkletCard from "../components/BookmarkletCard";
import Toast from "../components/Toast";
import { useApi } from "../hooks/useApi";
import { integrationService } from "../services/productService";
import { formatDateTime, textOrDash } from "../utils/format";

export default function SettingsPage() {
  const connectors = useApi(() => integrationService.status(), "integrations-status");
  const logs = useApi(() => integrationService.logs(30), "integrations-logs");

  const [keyword, setKeyword] = useState("");
  const [dryRun, setDryRun] = useState(true);
  const [syncingKey, setSyncingKey] = useState(null);
  const [toast, setToast] = useState(null);
  const dismissToast = useCallback(() => setToast(null), []);

  async function handleSync(platformKey) {
    setSyncingKey(platformKey);
    try {
      const res = await integrationService.sync(platformKey, {
        keyword: keyword.trim() || null,
        limit: 20,
        dry_run: dryRun,
      });
      if (res.status === "success") {
        setToast({
          type: "success",
          message: `Synced ${res.items_fetched} offer(s) (${res.items_created} created, ${res.items_updated} updated).`,
        });
      } else {
        setToast({
          type: "error",
          message: res.error_message || `Sync finished with status: ${res.status}`,
        });
      }
      connectors.reload();
      logs.reload();
    } catch (err) {
      setToast({ type: "error", message: err.message });
    } finally {
      setSyncingKey(null);
    }
  }

  return (
    <>
      <header className="topbar">
        <div>
          <h1>Settings &amp; Marketplace Integrations</h1>
          <p>Authorized official API connectors, sync audit logs, and data freshness.</p>
        </div>
        <Link to="/opportunities" className="btn btn-secondary">
          Scoring Weights
        </Link>
      </header>

      <section className="panel">
        <BookmarkletCard />
      </section>

      <section className="panel">
        <h3>Authorized API Connectors</h3>
        <p className="muted small" style={{ marginTop: -8, marginBottom: 16 }}>
          API credentials are stored exclusively in <code>backend/.env</code> and never exposed
          in the browser or committed to Git. See <code>docs/marketplace-api-guide.md</code> for setup steps.
        </p>

        <div className="filters">
          <label className="filter-field" style={{ flex: "1 1 240px" }}>
            <span>Sync keyword (optional)</span>
            <input
              type="text"
              placeholder="e.g. mini vacuum, skincare…"
              value={keyword}
              onChange={(e) => setKeyword(e.target.value)}
            />
          </label>
          <label className="checkbox-field" style={{ alignSelf: "flex-end", paddingBottom: 8 }}>
            <input
              type="checkbox"
              checked={dryRun}
              onChange={(e) => setDryRun(e.target.checked)}
            />
            <span>Dry-run (fetch &amp; validate without writing to DB)</span>
          </label>
        </div>

        <div className="connector-grid">
          {(connectors.data || []).map((c) => (
            <div key={c.platform_key} className="connector-card">
              <div className="section-header" style={{ marginBottom: 10 }}>
                <div>
                  <h4 style={{ margin: "0 0 4px" }}>{c.platform_name}</h4>
                  <small className="muted">{c.connector_name}</small>
                </div>
                <span className={c.configured ? "badge" : "demo-pill"}>
                  {c.configured ? (
                    <>
                      <CheckCircle2 size={13} style={{ verticalAlign: "middle", marginRight: 4 }} />
                      Configured
                    </>
                  ) : (
                    <>
                      <ShieldAlert size={13} style={{ verticalAlign: "middle", marginRight: 4 }} />
                      Not configured
                    </>
                  )}
                </span>
              </div>

              <p className="muted small">{c.notes}</p>

              {c.missing_env_vars.length > 0 && (
                <div className="env-list">
                  <small className="muted">
                    <KeyRound size={12} style={{ verticalAlign: "middle", marginRight: 4 }} />
                    Missing in <code>backend/.env</code>:
                  </small>
                  <code>{c.missing_env_vars.join(", ")}</code>
                </div>
              )}

              <p className="muted small" style={{ margin: "10px 0" }}>
                Required scopes: <code>{c.required_scopes.join(", ")}</code>
                <br />
                Last sync: {formatDateTime(c.last_sync_at)}{" "}
                {c.last_sync_status ? `(${c.last_sync_status})` : ""}
              </p>

              <div className="header-actions">
                <button
                  type="button"
                  className="btn btn-primary btn-sm"
                  onClick={() => handleSync(c.platform_key)}
                  disabled={syncingKey !== null}
                >
                  <RefreshCw size={14} className={syncingKey === c.platform_key ? "spin" : ""} />
                  {syncingKey === c.platform_key ? "Syncing..." : "Run Sync"}
                </button>
                <a
                  href={c.official_docs_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="btn btn-secondary btn-sm"
                >
                  Official Portal <ExternalLink size={13} />
                </a>
              </div>
            </div>
          ))}
        </div>
      </section>

      <section className="panel">
        <h3>Sync History &amp; Data Freshness</h3>
        {logs.data?.length ? (
          <div className="table-wrap history-table-wrap">
            <table className="history-table">
              <thead>
                <tr>
                  <th scope="col">Time</th>
                  <th scope="col">Platform</th>
                  <th scope="col">Mode</th>
                  <th scope="col">Status</th>
                  <th scope="col" className="num">Fetched</th>
                  <th scope="col" className="num">Created / Updated</th>
                  <th scope="col" className="num">Snapshots</th>
                  <th scope="col">Notes / Error</th>
                </tr>
              </thead>
              <tbody>
                {logs.data.map((row) => (
                  <tr key={row.id}>
                    <td className="nowrap">{formatDateTime(row.started_at)}</td>
                    <td>{textOrDash(row.platform_name)}</td>
                    <td><code>{row.mode}</code></td>
                    <td>
                      <span
                        className={`issue-tag ${row.status === "success" ? "status-ok" : row.status === "skipped_unconfigured" ? "issue-duplicate" : "issue-error"}`}
                      >
                        {row.status}
                      </span>
                    </td>
                    <td className="num">{row.items_fetched}</td>
                    <td className="num">{row.items_created} / {row.items_updated}</td>
                    <td className="num">{row.snapshots_created}</td>
                    <td className="muted">{textOrDash(row.error_message)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="muted">No API sync runs recorded yet.</p>
        )}
      </section>

      <Toast toast={toast} onDismiss={dismissToast} />
    </>
  );
}
