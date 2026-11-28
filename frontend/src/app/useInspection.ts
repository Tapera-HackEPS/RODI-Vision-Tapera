import { useCallback, useEffect, useState } from "react";
import { api } from "../api/client";
import type { Inspection } from "../api/types";

/** Server is the source of truth: reload after every step, so a page reload resumes. */
export function useInspection(id: string) {
  const [data, setData] = useState<Inspection | null>(null);
  const [error, setError] = useState<string | null>(null);
  const reload = useCallback(async () => {
    try { setData(await api.getInspection(id)); setError(null); }
    catch (e) { setError((e as Error).message); }
  }, [id]);
  useEffect(() => { void reload(); }, [reload]);
  return { data, error, reload };
}
