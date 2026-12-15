"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import type { AnalyticsResponse, ChartPoint } from "@/lib/types";

const COLORS = ["#2563EB", "#3B82F6", "#1B3A5F", "#0A1628", "#64748B", "#94A3B8"];

function normalize(points: ChartPoint[] | undefined): ChartPoint[] {
  if (!points?.length) return [];
  return points.map((p) => ({
    ...p,
    name: String(p.name ?? p.date ?? p.label ?? "—"),
    value: Number(p.value ?? p.count ?? 0),
  }));
}

function ChartCard({
  title,
  children,
  empty,
}: {
  title: string;
  children: React.ReactNode;
  empty?: boolean;
}) {
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">{title}</CardTitle>
      </CardHeader>
      <CardContent className="h-72">
        {empty ? (
          <p className="flex h-full items-center justify-center text-sm text-muted-foreground">
            No data yet. Connect an account and sync emails.
          </p>
        ) : (
          children
        )}
      </CardContent>
    </Card>
  );
}

export function AnalyticsCharts({
  data,
  compact,
}: {
  data: AnalyticsResponse | null;
  compact?: boolean;
}) {
  const volume = normalize(data?.email_volume);
  const priority = normalize(data?.priority_distribution);
  const actions = normalize(data?.actions_by_status);
  const categories = normalize(data?.category_distribution);

  const grid = compact
    ? "grid gap-4 md:grid-cols-2"
    : "grid gap-6 lg:grid-cols-2";

  return (
    <div className={grid}>
      <ChartCard title="Email volume over time" empty={!volume.length}>
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={volume} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
            <XAxis dataKey="name" tick={{ fontSize: 11, fill: "#5C6B7A" }} />
            <YAxis tick={{ fontSize: 11, fill: "#5C6B7A" }} allowDecimals={false} />
            <Tooltip />
            <Line
              type="monotone"
              dataKey="value"
              stroke="#2563EB"
              strokeWidth={2}
              dot={{ r: 3, fill: "#2563EB" }}
              name="Emails"
            />
          </LineChart>
        </ResponsiveContainer>
      </ChartCard>

      <ChartCard title="Priority distribution" empty={!priority.length}>
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie
              data={priority}
              dataKey="value"
              nameKey="name"
              cx="50%"
              cy="50%"
              outerRadius={90}
              label={({ name, percent }) =>
                `${name} ${((percent ?? 0) * 100).toFixed(0)}%`
              }
            >
              {priority.map((_, i) => (
                <Cell key={i} fill={COLORS[i % COLORS.length]} />
              ))}
            </Pie>
            <Tooltip />
            <Legend />
          </PieChart>
        </ResponsiveContainer>
      </ChartCard>

      <ChartCard title="Actions by status" empty={!actions.length}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={actions} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
            <XAxis dataKey="name" tick={{ fontSize: 11, fill: "#5C6B7A" }} />
            <YAxis tick={{ fontSize: 11, fill: "#5C6B7A" }} allowDecimals={false} />
            <Tooltip />
            <Bar dataKey="value" fill="#1B3A5F" name="Actions" radius={[4, 4, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </ChartCard>

      <ChartCard title="Category distribution" empty={!categories.length}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart
            data={categories}
            layout="vertical"
            margin={{ top: 8, right: 16, left: 8, bottom: 0 }}
          >
            <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
            <XAxis type="number" tick={{ fontSize: 11, fill: "#5C6B7A" }} />
            <YAxis
              type="category"
              dataKey="name"
              width={100}
              tick={{ fontSize: 11, fill: "#5C6B7A" }}
            />
            <Tooltip />
            <Bar dataKey="value" fill="#2563EB" name="Count" radius={[0, 4, 4, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </ChartCard>
    </div>
  );
}