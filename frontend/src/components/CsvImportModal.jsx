import { useId, useState } from "react";
import { Download, FileSpreadsheet, RefreshCw, Upload } from "lucide-react";

import Modal from "./Modal";
import { productService, snapshotService } from "../services/productService";

/**
 * Two-mode CSV import (Products CSV or Historical Snapshots CSV):
 * 1. Picking a file immediately runs a server-side dry-run preview.
 * 2. User reviews counts + duplicate/error rows, then clicks Import.
 */
export default function CsvImportModal({
  defaultTab = "products",
  onImported,
  onClose,
}) {
  const inputId = useId();
  const [tab, setTab] = useState(defaultTab);
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState(null);
  const [busy, setBusy] = useState(false);
  const [phase, setPhase] = useState("idle"); // idle | previewing | importing
  const [error, setError] = useState("");

  const isSnapshots = tab === "snapshots";
  const templateUrl = isSnapshots
    ? snapshotService.importTemplateUrl
    : productService.importTemplateUrl;
  const runImport = (selectedFile, dryRun) =>
    isSnapshots
      ? snapshotService.importCsv(selectedFile, { dryRun })
      : productService.importCsv(selectedFile, { dryRun });

  function switchTab(nextTab) {
    if (busy || nextTab === tab) return;
    setTab(nextTab);
    setFile(null);
    setPreview(null);
    setError("");
  }

  async function handleFileChange(event) {
    const selected = event.target.files?.[0] || null;
    event.target.value = "";
    setFile(selected);
    setPreview(null);
    setError("");
    if (!selected) return;

    setBusy(true);
    setPhase("previewing");
    try {
      const result = await runImport(selected, true);
      setPreview(result);
    } catch (err) {
      setError(err.message || "Could not read CSV file.");
    } finally {
      setBusy(false);
      setPhase("idle");
    }
  }

  async function handleImport() {
    if (!file || busy) return;
    setBusy(true);
    setPhase("importing");
    setError("");
    try {
      const result = await runImport(file, false);
      onImported(result, tab);
    } catch (err) {
      setError(err.message || "Import failed.");
      setBusy(false);
      setPhase("idle");
    }
  }

  const itemNoun = isSnapshots ? "snapshot" : "product";

  return (
    <Modal title="Import from CSV" onClose={onClose} size="lg" busy={busy}>
      <div className="modal-body">
        <div className="tab-switch" role="tablist" aria-label="Import type">
          <button
            type="button"
            role="tab"
            aria-selected={!isSnapshots}
            className={!isSnapshots ? "active" : ""}
            onClick={() => switchTab("products")}
            disabled={busy}
          >
            Products CSV
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={isSnapshots}
            className={isSnapshots ? "active" : ""}
            onClick={() => switchTab("snapshots")}
            disabled={busy}
          >
            Historical Snapshots CSV
          </button>
        </div>

        <p className="form-note">
          {isSnapshots
            ? "Upload timestamped historical observations (comma or semicolon separated, up to 1,000 rows). Each row matches an existing product by product_id or product_url."
            : "Upload a UTF-8 CSV file (comma or semicolon separated, up to 500 rows). Imported products are treated as user-provided data, not live marketplace feeds."}
        </p>

        <div className="csv-toolbar">
          <label
            htmlFor={inputId}
            className={`btn btn-secondary ${busy ? "is-disabled" : ""}`}
          >
            <FileSpreadsheet size={16} />
            {file ? "Choose another CSV" : "Choose CSV file"}
          </label>
          <input
            id={inputId}
            type="file"
            accept=".csv,text/csv"
            className="sr-only"
            onChange={handleFileChange}
            disabled={busy}
          />

          <a href={templateUrl} download className="btn btn-ghost btn-sm">
            <Download size={16} />
            {isSnapshots ? "Download snapshots template" : "Download products template"}
          </a>
        </div>

        {file && (
          <p className="muted small csv-filename">
            Selected: <strong>{file.name}</strong> ({Math.max(1, Math.round(file.size / 1024))} KB)
          </p>
        )}

        {phase === "previewing" && (
          <div className="csv-status" role="status">
            <RefreshCw size={18} className="spin" />
            <span>Checking CSV rows…</span>
          </div>
        )}

        {error && <p className="form-error" role="alert">{error}</p>}

        {preview && (
          <div className="csv-preview">
            <div className="csv-summary">
              <div className="csv-stat">
                <span>Rows read</span>
                <strong>{preview.total_rows}</strong>
              </div>
              <div className="csv-stat csv-stat-ok">
                <span>Ready to import</span>
                <strong>{preview.created}</strong>
              </div>
              <div className="csv-stat csv-stat-warn">
                <span>Duplicates skipped</span>
                <strong>{preview.skipped_duplicates}</strong>
              </div>
              <div className="csv-stat csv-stat-err">
                <span>Invalid rows</span>
                <strong>{preview.failed}</strong>
              </div>
            </div>

            {preview.issues.length > 0 && (
              <div className="csv-issues-wrap">
                <h4>Skipped &amp; invalid rows ({preview.issues.length})</h4>
                <table className="csv-issues-table">
                  <thead>
                    <tr>
                      <th scope="col">Row</th>
                      <th scope="col">Status</th>
                      <th scope="col">Product</th>
                      <th scope="col">Reason</th>
                    </tr>
                  </thead>
                  <tbody>
                    {preview.issues.map((item, i) => (
                      <tr key={`${item.row}-${i}`}>
                        <td>{item.row}</td>
                        <td>
                          <span className={`issue-tag issue-${item.status}`}>
                            {item.status === "duplicate" ? "Duplicate" : "Error"}
                          </span>
                        </td>
                        <td>{item.product_name || "—"}</td>
                        <td>{item.reason}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {preview.total_rows === 0 && (
              <p className="muted">This CSV only has a header row and no data rows.</p>
            )}
          </div>
        )}
      </div>

      <div className="modal-footer">
        <button type="button" className="btn btn-secondary" onClick={onClose} disabled={busy}>
          Cancel
        </button>
        <button
          type="button"
          className="btn btn-primary"
          onClick={handleImport}
          disabled={busy || !preview || preview.created === 0}
        >
          <Upload size={16} />
          {phase === "importing"
            ? "Importing..."
            : preview && preview.created > 0
              ? `Import ${preview.created} ${itemNoun}${preview.created === 1 ? "" : "s"}`
              : "Import"}
        </button>
      </div>
    </Modal>
  );
}
