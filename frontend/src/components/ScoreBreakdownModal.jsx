import { Link } from "react-router-dom";

import Modal from "./Modal";
import { formatDateTime } from "../utils/format";

const TREND_LABELS = {
  trending: "Trending",
  emerging: "Emerging",
  stable: "Stable",
  saturated: "Saturated",
  declining: "Declining",
  insufficient_data: "Insufficient data",
};

/** Transparent 6-factor score breakdown modal (no black-box scores). */
export default function ScoreBreakdownModal({ item, onClose }) {
  const { breakdown } = item;

  return (
    <Modal title={`Score Breakdown — ${item.product_name}`} onClose={onClose} size="lg">
      <div className="modal-body">
        <div className="score-hero">
          <div className="score-circle">
            <strong>{Math.round(Number(item.total_score))}</strong>
            <span>/ 100</span>
          </div>
          <div>
            <p className="tag-row">
              <span className={`trend-pill trend-${item.trend_status}`}>
                {TREND_LABELS[item.trend_status] || item.trend_status}
              </span>
              <span className="source-pill">
                Data completeness: {Math.round(Number(item.data_completeness))}%
              </span>
              {item.is_demo && <span className="demo-pill">DEMO</span>}
            </p>
            <p className="muted small">{breakdown.trend_explanation}</p>
            <p className="muted small">
              Calculated: {formatDateTime(item.calculated_at)} · {breakdown.snapshot_count} snapshot
              {breakdown.snapshot_count === 1 ? "" : "s"}
            </p>
          </div>
        </div>

        {breakdown.missing_indicators.length > 0 && (
          <p className="warn-note">
            Missing indicators ({breakdown.missing_indicators.join(", ")}) are not
            fabricated. Total score is weighted across the available indicators only.
          </p>
        )}

        <div className="factor-list">
          {breakdown.factors.map((f) => (
            <div key={f.key} className="factor-row">
              <div className="factor-head">
                <strong>{f.label}</strong>
                <span className="muted small">
                  Weight {f.configured_weight}%
                  {f.available && f.effective_weight !== f.configured_weight
                    ? ` (effective ${f.effective_weight}%)`
                    : ""}
                </span>
                <strong className="factor-val">
                  {f.available ? `${Math.round(f.score)} / 100` : "—"}
                </strong>
              </div>
              <div className="progress-track">
                <div
                  className={`progress-fill ${f.available ? "" : "is-missing"}`}
                  style={{ width: `${f.available ? Math.min(100, f.score) : 0}%` }}
                />
              </div>
              <p className="muted small">{f.note}</p>
            </div>
          ))}
        </div>
      </div>

      <div className="modal-footer">
        <Link to={`/products/${item.product_id}`} className="btn btn-secondary" onClick={onClose}>
          Open Product Detail
        </Link>
        <button type="button" className="btn btn-primary" onClick={onClose}>
          Close
        </button>
      </div>
    </Modal>
  );
}
