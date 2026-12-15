"use client";

import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { EmailListItem, EmailQueryParams } from "@/lib/types";

export function useEmails(initialParams: EmailQueryParams) {
  const [params, setParams] = useState<EmailQueryParams>({
    page_size: 10,
    ...initialParams,
  });
  const [emails, setEmails] = useState<EmailListItem[]>([]);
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
      const res = await api.emails({ ...params, page, page_size: pageSize });
      setEmails(res.items);
      setPages(Math.max(1, res.pages || 1));
      setTotal(res.total || 0);
    } catch (e) {
      setEmails([]);
      setTotal(0);
      setPages(1);
      setError(e instanceof Error ? e.message : "Failed to load emails");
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

  return {
    emails,
    loading,
    error,
    page,
    pages,
    total,
    pageSize,
    setPage,
    setPageSize,
    params,
    setParams,
    reload: load,
  };
}
