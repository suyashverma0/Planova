import { CheckCircle2, Clock, TrendingUp } from "lucide-react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/Card";

interface AdherenceCardProps {
  adherencePercentage: number;
  totalActualMinutes: number;
  recentProgressCount: number;
}

function formatMinutes(minutes: number): string {
  const hours = Math.floor(minutes / 60);
  const mins = minutes % 60;
  if (hours === 0) return `${mins}m`;
  if (mins === 0) return `${hours}h`;
  return `${hours}h ${mins}m`;
}

export function AdherenceCard({
  adherencePercentage,
  totalActualMinutes,
  recentProgressCount,
}: AdherenceCardProps) {
  const clamped = Math.max(0, Math.min(100, adherencePercentage));

  return (
    <Card>
      <CardHeader>
        <div className="flex items-center justify-between gap-3">
          <div>
            <CardTitle>Schedule Adherence</CardTitle>
            <CardDescription>
              Completed sessions versus skipped or missed past sessions
            </CardDescription>
          </div>
          <span className="inline-flex h-10 w-10 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600">
            <TrendingUp className="h-5 w-5" aria-hidden="true" />
          </span>
        </div>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="flex items-baseline justify-between">
          <span className="text-3xl font-bold text-slate-900">
            {clamped.toFixed(1)}%
          </span>
          <span className="text-xs font-medium text-slate-500">
            {clamped >= 80
              ? "On track"
              : clamped >= 50
                ? "Needs attention"
                : "Behind schedule"}
          </span>
        </div>

        <div
          className="h-2.5 w-full overflow-hidden rounded-full bg-slate-100"
          role="progressbar"
          aria-valuenow={Math.round(clamped)}
          aria-valuemin={0}
          aria-valuemax={100}
          aria-label="Schedule adherence"
        >
          <div
            className="h-full rounded-full bg-indigo-600 transition-all"
            style={{ width: `${clamped}%` }}
          />
        </div>

        <div className="grid grid-cols-2 gap-3 pt-1">
          <div className="rounded-lg border border-slate-100 bg-slate-50 p-3">
            <div className="flex items-center gap-1.5 text-xs text-slate-500">
              <Clock className="h-3.5 w-3.5 text-slate-400" aria-hidden="true" />
              <span>Logged Time</span>
            </div>
            <p className="mt-1 text-base font-semibold text-slate-900">
              {formatMinutes(totalActualMinutes)}
            </p>
          </div>
          <div className="rounded-lg border border-slate-100 bg-slate-50 p-3">
            <div className="flex items-center gap-1.5 text-xs text-slate-500">
              <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" aria-hidden="true" />
              <span>Progress Events</span>
            </div>
            <p className="mt-1 text-base font-semibold text-slate-900">
              {recentProgressCount}
            </p>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
