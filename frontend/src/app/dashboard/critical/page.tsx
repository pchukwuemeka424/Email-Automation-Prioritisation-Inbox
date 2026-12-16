"use client";

import { useState } from "react";
import {
  EmailFilters,
  type EmailFilterState,
} from "@/components/emails/email-filters";
import { EmailList } from "@/components/emails/email-list";
import { PageIntro } from "@/components/shared/page-intro";
import { Pagination } from "@/components/shared/pagination";
import { useEmails } from "@/hooks/use-emails";

export default function CriticalEmailsPage() {
  const [filters, setFilters] = useState<EmailFilterState>({
    search: "",
    classification: "CRITICAL",
    min_priority: "",
  });

  const {
    emails,
    loading,
    error,
    page,
    pages,
    total,
    pageSize,
    setPage,
    setPageSize,
    setParams,
  } = useEmails({
    classification: "CRITICAL",
    page_size: 10,
  });

  function applyFilters() {
    setPage(1);
    setParams({
      classification: filters.classification || "CRITICAL",
      min_priority: filters.min_priority
        ? Number(filters.min_priority)
        : undefined,
      search: filters.search || undefined,
      page_size: pageSize,
    });
  }

  return (
    <div className="space-y-6">
      <PageIntro
        eyebrow="Attention"
        title="Critical"
        description="Immediate-attention mail scored 90+ by AI."
      />
      <EmailFilters value={filters} onChange={setFilters} onSubmit={applyFilters} />
      <EmailList emails={emails} loading={loading} error={error} />
      <Pagination
        page={page}
        pages={pages}
        total={total}
        pageSize={pageSize}
        onPageChange={setPage}
        onPageSizeChange={setPageSize}
        label="emails"
      />
    </div>
  );
}
