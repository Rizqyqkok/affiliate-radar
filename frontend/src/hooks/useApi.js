import { useCallback, useEffect, useRef, useState } from "react";

/**
 * Load data from the API whenever `key` changes.
 *
 * loading is derived (no synchronous setState inside the effect):
 * it is true while the stored result belongs to an older key.
 * Previous data is kept while reloading so the page doesn't flash.
 */
export function useApi(fetcher, key) {
  const fetcherRef = useRef(fetcher);
  const [reloadToken, setReloadToken] = useState(0);
  const [result, setResult] = useState({ key: null, data: null, error: null });
  const fullKey = `${key}#${reloadToken}`;

  useEffect(() => {
    fetcherRef.current = fetcher;
  });

  useEffect(() => {
    let cancelled = false;
    fetcherRef.current().then(
      (data) => {
        if (!cancelled) setResult({ key: fullKey, data, error: null });
      },
      (error) => {
        if (!cancelled) setResult({ key: fullKey, data: null, error });
      },
    );
    return () => {
      cancelled = true;
    };
  }, [fullKey]);

  const reload = useCallback(() => setReloadToken((t) => t + 1), []);
  const isCurrent = result.key === fullKey;

  return {
    data: result.data,
    error: isCurrent ? result.error : null,
    loading: !isCurrent,
    reload,
  };
}
