import { useState, useEffect, useCallback } from 'react';

export default function useFetch(url, ms = 0) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const run = useCallback(() => {
    if (!url) { 
      setLoading(false); 
      return; 
    }
    fetch(url)
      .then(r => {
        if (!r.ok) throw new Error(`HTTP error! status: ${r.status}`);
        return r.json();
      })
      .then(d => { 
        setData(d); 
        setLoading(false); 
        setError(null); 
      })
      .catch(e => { 
        setError(e.message); 
        setLoading(false); 
      });
  }, [url]);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    run();
    if (!ms) return;
    const id = setInterval(run, ms);
    return () => clearInterval(id);
  }, [run, ms]);

  return { data, loading, error, refetch: run };
}
