"use client";

import { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "@/lib/api";
import type { AnalyticsResponse } from "@/lib/types";
import { PageIntro } from "@/components/shared/page-intro";
import { PageLoading } from "@/components/shared/page-status";
import { AlertBanner } from "@/components/ui/alert-banner";

function ChartCard({
  title,
  data,
  dataKey,
  nameKey,
}: {
  title: string;
  data: Record<string, string | number>[];
  dataKey: string;
  nameKey: string;
}) {
  return (
    <section className="panel p-5">
      <h2 className="mb-4 text-sm font-semibold text-navy">{title}</h2>
      <div className="h-64">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data}>
            <CartesianGrid strokeDasharray="3 3" stroke="#E4DFD3" />
            <XAxis dataKey={nameKey} tick={{ fontSize: 11, fill: "#5C6570" }} />
            <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "#5C6570" }} />
            <Tooltip />
            <Bar dataKey={dataKey} fill="#14181F" radius={[6, 6, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </section>
  );
}

export default function AnalyticsPage() {
  const [data, setData] = useState<AnalyticsResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void api
      .analytics()
      .then(setData)
      .catch((e) =>
        setError(e instanceof Error ? e.message : "Failed to load analytics")
      );
  }, []);

  if (error) {
    return <AlertBanner>{error}</AlertBanner>;
  }

  if (!data) {
    return <PageLoading label="Loading analytics" />;
  }

  const volume = data.email_volume.map((row) => ({
    name: String(row.date || row.name || ""),
    value: Number(row.count || row.value || 0),
  }));
  const completion = data.action_completion_trends.map((row) => ({
    name: String(row.date || row.name || ""),
    value: Number(row.count || row.value || 0),
  }));

  return (
    <div className="space-y-6">
      <PageIntro
        eyebrow="Trends"
        title="Analytics"
        description="Email volume, priority mix, and action completion from your connected mailboxes."
      />
      <div className="grid gap-4 lg:grid-cols-2">
        <ChartCard title="Email volume" data={volume} dataKey="value" nameKey="name" />
        <ChartCard
          title="Priority distribution"
          data={data.priority_distribution}
          dataKey="value"
          nameKey="name"
        />
        <ChartCard
          title="Actions by status"
          data={data.actions_by_status}
          dataKey="value"
          nameKey="name"
        />
        <ChartCard
          title="Action completion"
          data={completion}
          dataKey="value"
          nameKey="name"
        />
      </div>
    </div>
  );
}
