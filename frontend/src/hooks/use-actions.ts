"use client";

import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { ActionItem, ActionQueryParams } from "@/lib/types";

export function useActions(initialParams: ActionQueryParams) {
  const [params, setParams] = useState<ActionQueryParams>({
    page_size: 10,
    ...initialParams,
  });
  const [actions, setActions] = useState<ActionItem[]>([]);
  const [page, setPage] = useState(1);
  const [pages, setPages] = useState(1);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const pageSize = params.page_size || 10;

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.actions({ ...params, page, page_size: pageSize });
      setActions(res.items);
      setPages(Math.max(1, res.pages || 1));
      setTotal(res.total || 0);
    } catch (e) {
      setActions([]);
      setTotal(0);
      setPages(1);
      setError(e instanceof Error ? e.message : "Failed to load actions");
    } finally {
      setLoading(false);
    }
  }, [params, page, pageSize]);

  useEffect(() => {
    void load();
  }, [load]);

  const setPageSize = useCallback((size: number) => {
    setPage(1);
    setParams((p) => ({ ...p, page_size: size }));
  }, []);

  const updateStatus = useCallback(
    async (id: string, status: ActionItem["status"]) => {
      try {
        setError(null);
        await api.updateAction(id, { status });
        await load();
      } catch (e) {
        setError(e instanceof Error ? e.message : "Failed to update action");
      }
    },
    [load]
  );

  return {
    actions,
    loading,
    error,
    page,
    pages,
    total,
    pageSize,
    params,
    setPage,
    setPageSize,
    setParams,
    reload: load,
    complete: (id: string) => updateStatus(id, "completed"),
    dismiss: (id: string) => updateStatus(id, "dismissed"),
  };
}
