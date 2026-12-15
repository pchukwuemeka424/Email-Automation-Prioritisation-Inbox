"use client";

import { ActionList } from "@/components/actions/action-list";
import { PageIntro } from "@/components/shared/page-intro";
import { Pagination } from "@/components/shared/pagination";
import { useActions } from "@/hooks/use-actions";

export default function DeadlinesPage() {
  const {
    actions,
    loading,
    error,
    page,
    pages,
    total,
    pageSize,
    setPage,
    setPageSize,
    complete,
    dismiss,
  } = useActions({
    has_deadline: true,
    upcoming_only: true,
    status: "pending",
    page_size: 10,
  });

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <PageIntro
        title="Deadlines"
        description="Upcoming dates extracted from important messages."
      />
      <ActionList
        actions={actions}
        loading={loading}
        error={error}
        onComplete={complete}
        onDismiss={dismiss}
      />
      <Pagination
        page={page}
        pages={pages}
        total={total}
        pageSize={pageSize}
        onPageChange={setPage}
        onPageSizeChange={setPageSize}
        label="deadlines"
      />
    </div>
  );
}
