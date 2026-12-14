import { useEffect, useState } from "react";

// Runs an async loader whenever deps change; returns { data, error, loading }.
export function useApi(loader, deps) {
  const [s, setS] = useState({ data: null, error: null, loading: true });
  useEffect(() => {
    let live = true;
    setS((p) => ({ ...p, loading: true, error: null }));
    loader().then((data) => live && setS({ data, error: null, loading: false }))
      .catch((e) => live && setS({ data: null, error: e.message, loading: false }));
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
  return s;
}
