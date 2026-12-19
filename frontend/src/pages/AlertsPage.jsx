import { useCallback, useState } from "react";
import { Link } from "react-router-dom";
import { Bell, CheckCheck, RefreshCw, Trash2 } from "lucide-react";

import Toast from "../components/Toast";
import { useApi } from "../hooks/useApi";
import { intelligenceService } from "../services/productService";
import { formatDateTime } from "../utils/format";

export default function AlertsPage() {
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [checking, setChecking] = useState(false);
  const [toast, setToast] = useState(null);
  const dismissToast = useCallback(() => setToast(null), []);

  const alerts = useApi(
    () => intelligenceService.alerts(unreadOnly),
    `alerts-${unreadOnly}`,
  );

  async function handleCheck() {
    setChecking(true);
    try {
      const res = await intelligenceService.checkAlerts();
      setToast({
        type: "success",
        message: `Generated ${res.created} new alert(s). Unread: ${res.unread_total}.`,
      });
      alerts.reload();
    } catch (err) {
      setToast({ type: "error", message: err.message });
    } finally {
      setChecking(false);
    }
  }

  async function handleRead(id) {
    await intelligenceService.markAlertRead(id, true);
    alerts.reload();
  }

  async function handleReadAll() {
    const res = await intelligenceService.markAllAlertsRead();
    setToast({ type: "success", message: `Marked ${res.marked_read} alert(s) as read.` });
    alerts.reload();
  }

  async function handleDelete(id) {
    await intelligenceService.deleteAlert(id);
    alerts.reload();
  }

  return (
    <>
      <header className="topbar">
        <div>
          <h1>Alerts</h1>
          <p>Notifications from price drops, commission increases, trend spikes, and watchlist targets.</p>
        </div>
        <div className="header-actions">
          <button type="button" className="btn btn-secondary" onClick={handleReadAll}>
            <CheckCheck size={16} /> Mark All Read
          </button>
          <button type="button" className="btn btn-primary" onClick={handleCheck} disabled={checking}>
            <RefreshCw size={16} className={checking ? "spin" : ""} />
            {checking ? "Checking..." : "Check Now"}
          </button>
        </div>
      </header>

      <section className="panel">
        <div className="tab-switch" role="tablist">
          <button type="button" role="tab" aria-selected={!unreadOnly} className={!unreadOnly ? "active" : ""} onClick={() => setUnreadOnly(false)}>
            All Alerts
          </button>
          <button type="button" role="tab" aria-selected={unreadOnly} className={unreadOnly ? "active" : ""} onClick={() => setUnreadOnly(true)}>
            Unread Only
          </button>
        </div>

        {!alerts.data ? (
          <div className="state-box" role="status">
            <RefreshCw size={22} className="spin" />
            <p>Loading alerts…</p>
          </div>
        ) : alerts.data.length === 0 ? (
          <div className="state-box">
            <Bell size={32} />
            <h3>No alerts</h3>
            <p>Click &quot;Check Now&quot; to scan your watchlist targets, recent snapshots, and trending scores.</p>
          </div>
        ) : (
          <div className="alert-list">
            {alerts.data.map((a) => (
              <div key={a.id} className={`alert-card ${a.is_read ? "is-read" : ""}`}>
                <div style={{ flex: 1 }}>
                  <div className="tag-row" style={{ marginBottom: 6 }}>
                    <span className={`issue-tag ${a.severity === "high" ? "issue-error" : "issue-duplicate"}`}>
                      {a.alert_type.replace("_", " ")}
                    </span>
                    {!a.is_read && <span className="demo-pill">UNREAD</span>}
                    <small className="muted">{formatDateTime(a.created_at)}</small>
                  </div>
                  <h4 style={{ margin: "0 0 4px" }}>
                    <Link to={`/products/${a.product_id}`}>{a.title}</Link>
                  </h4>
                  <p className="muted small" style={{ margin: 0 }}>{a.message}</p>
                </div>
                <div className="header-actions">
                  {!a.is_read && (
                    <button type="button" className="btn btn-secondary btn-sm" onClick={() => handleRead(a.id)}>
                      Mark Read
                    </button>
                  )}
                  <button
                    type="button"
                    className="icon-btn icon-btn-danger"
                    onClick={() => handleDelete(a.id)}
                    aria-label="Delete alert"
                  >
                    <Trash2 size={15} />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      <Toast toast={toast} onDismiss={dismissToast} />
    </>
  );
}
