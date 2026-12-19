import { useState } from "react";
import { AlertTriangle, Trash2 } from "lucide-react";

import Modal from "./Modal";

/** Two-step delete: nothing is deleted until "Delete product" is clicked. */
export default function DeleteProductDialog({ product, onCancel, onConfirm }) {
  const [deleting, setDeleting] = useState(false);
  const [error, setError] = useState("");

  async function handleDelete() {
    setDeleting(true);
    setError("");
    try {
      await onConfirm(product);
    } catch (err) {
      setError(err.message || "Delete failed.");
      setDeleting(false);
    }
  }

  return (
    <Modal title="Delete product?" onClose={onCancel} size="sm" busy={deleting}>
      <div className="modal-body">
        <div className="danger-note">
          <AlertTriangle size={20} />
          <p>
            You are about to permanently delete{" "}
            <strong>{product.product_name}</strong>
            {product.platform_name ? ` (${product.platform_name})` : ""}. This
            cannot be undone.
          </p>
        </div>
        {error && <p className="form-error" role="alert">{error}</p>}
      </div>
      <div className="modal-footer">
        <button
          type="button"
          className="btn btn-secondary"
          onClick={onCancel}
          disabled={deleting}
          data-autofocus
        >
          Cancel
        </button>
        <button
          type="button"
          className="btn btn-danger"
          onClick={handleDelete}
          disabled={deleting}
        >
          <Trash2 size={16} />
          {deleting ? "Deleting..." : "Delete product"}
        </button>
      </div>
    </Modal>
  );
}
