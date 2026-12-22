import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Spinner } from "@/components/ui/Spinner";
import { Alert } from "@/components/ui/Alert";
import type { ProductivitySummaryResponse } from "@/types/analytics";

interface ProductivityChartProps {
  days: 7 | 30;
  onDaysChange: (days: 7 | 30) => void;
  data?: ProductivitySummaryResponse;
  isLoading: boolean;
  errorMessage?: string | null;
}

function formatShortDate(isoDate: string): string {
  const parts = isoDate.split("-");
  if (parts.length !== 3) return isoDate;
  return `${parts[1]}/${parts[2]}`;
}

export function ProductivityChart({
  days,
  onDaysChange,
  data,
  isLoading,
  errorMessage,
}: ProductivityChartProps) {
  const hasActivity =
    Boolean(data?.series.length) &&
    data!.series.some((pt) => pt.planned_minutes > 0 || pt.actual_minutes > 0);

  const chartData =
    data?.series.map((point) => ({
      ...point,
      label: formatShortDate(point.date),
    })) ?? [];

  return (
    <Card>
      <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <CardTitle>Planned vs. Actual Productivity</CardTitle>
          <CardDescription>
            Daily scheduled minutes compared against logged study and work time
          </CardDescription>
        </div>
        <div className="flex items-center gap-2" role="group" aria-label="Productivity range">
          <Button
            type="button"
            size="sm"
            variant={days === 7 ? "primary" : "secondary"}
            onClick={() => onDaysChange(7)}
          >
            7 Days
          </Button>
          <Button
            type="button"
            size="sm"
            variant={days === 30 ? "primary" : "secondary"}
            onClick={() => onDaysChange(30)}
          >
            30 Days
          </Button>
        </div>
      </CardHeader>
      <CardContent className="space-y-4">
        {isLoading ? (
          <div className="flex h-64 items-center justify-center">
            <Spinner label="Loading productivity summary..." />
          </div>
        ) : errorMessage ? (
          <Alert variant="error" message={errorMessage} />
        ) : !data || !hasActivity ? (
          <div className="flex h-56 flex-col items-center justify-center rounded-lg border border-dashed border-slate-200 bg-slate-50 px-4 text-center">
            <p className="text-sm font-medium text-slate-700">
              No productivity activity recorded in the last {days} days.
            </p>
            <p className="mt-1 text-xs text-slate-500">
              Generate a schedule or log task progress to compare planned and actual minutes.
            </p>
          </div>
        ) : (
          <>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <div className="rounded-lg border border-slate-100 bg-slate-50 px-3.5 py-2.5">
                <p className="text-xs text-slate-500">Planned Minutes</p>
                <p className="mt-0.5 text-lg font-semibold text-slate-900">
                  {data.total_planned_minutes}m
                </p>
              </div>
              <div className="rounded-lg border border-slate-100 bg-slate-50 px-3.5 py-2.5">
                <p className="text-xs text-slate-500">Actual Minutes</p>
                <p className="mt-0.5 text-lg font-semibold text-slate-900">
                  {data.total_actual_minutes}m
                </p>
              </div>
              <div className="rounded-lg border border-slate-100 bg-slate-50 px-3.5 py-2.5">
                <p className="text-xs text-slate-500">Period Adherence</p>
                <p className="mt-0.5 text-lg font-semibold text-indigo-600">
                  {data.adherence_percentage.toFixed(1)}%
                </p>
              </div>
            </div>

            <div className="h-72 w-full" data-testid="productivity-chart-container">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData} margin={{ top: 8, right: 12, left: 0, bottom: 4 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="label" tick={{ fontSize: 12, fill: "#64748b" }} />
                  <YAxis tick={{ fontSize: 12, fill: "#64748b" }} unit="m" />
                  <Tooltip />
                  <Legend />
                  <Bar
                    dataKey="planned_minutes"
                    name="Planned (min)"
                    fill="#94a3b8"
                    radius={[4, 4, 0, 0]}
                  />
                  <Bar
                    dataKey="actual_minutes"
                    name="Actual (min)"
                    fill="#4f46e5"
                    radius={[4, 4, 0, 0]}
                  />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </>
        )}
      </CardContent>
    </Card>
  );
}
