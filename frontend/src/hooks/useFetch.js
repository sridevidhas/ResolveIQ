import { useCallback, useEffect, useRef, useState } from 'react';
import { errorMessage } from '../utils/validators';

// Loads data from an API function. Returns { data, loading, error, reload }.
// `deps` re-runs the request (e.g. when filters change); stale responses are ignored.
export function useFetch(fetcher, deps = [], { enabled = true } = {}) {
  const [state, setState] = useState({ data: null, loading: enabled, error: '' });
  const counter = useRef(0);
  const fetcherRef = useRef(fetcher);
  fetcherRef.current = fetcher;

  const run = useCallback(() => {
    const id = ++counter.current;
    setState((s) => ({ ...s, loading: true, error: '' }));
    return fetcherRef.current()
      .then((data) => { if (id === counter.current) setState({ data, loading: false, error: '' }); })
      .catch((err) => { if (id === counter.current) setState((s) => ({ ...s, loading: false, error: errorMessage(err) })); });
  }, []);

  useEffect(() => {
    if (enabled) run();
    return () => { counter.current += 1; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [enabled, ...deps]);

  return { ...state, reload: run };
}
