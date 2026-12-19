import { useEffect } from "react";
import { CheckCircle2, AlertCircle, X } from "lucide-react";

/** Small auto-hiding success / error message. */
export default function Toast({ toast, onDismiss }) {
  useEffect(() => {
    if (!toast) return undefined;
    const timer = setTimeout(onDismiss, 4000);
    return () => clearTimeout(timer);
  }, [toast, onDismiss]);

  if (!toast) return null;
  const Icon = toast.type === "error" ? AlertCircle : CheckCircle2;

  return (
    <div className={`toast toast-${toast.type}`} role="status" aria-live="polite">
      <Icon size={18} />
      <span>{toast.message}</span>
      <button type="button" className="icon-btn" onClick={onDismiss} aria-label="Dismiss">
        <X size={16} />
      </button>
    </div>
  );
}
