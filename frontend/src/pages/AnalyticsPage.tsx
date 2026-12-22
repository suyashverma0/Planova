import { useState } from "react";
import { CheckSquare, FolderKanban, Layers } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/Card";
import { Spinner } from "@/components/ui/Spinner";
import { Alert } from "@/components/ui/Alert";
import { AdherenceCard } from "@/features/analytics/AdherenceCard";
import { ProductivityChart } from "@/features/analytics/ProductivityChart";
import { OverdueTasksList } from "@/features/analytics/OverdueTasksList";
import { ProgressHistoryPanel } from "@/features/analytics/ProgressHistoryPanel";
import {
  useAnalyticsOverviewQuery,
  useProductivityQuery,
  useProgressListQuery,
} from "@/hooks/useAnalytics";
import { getApiErrorMessage } from "@/services/api";

export function AnalyticsPage() {
  const [days, setDays] = useState<7 | 30>(7);

  const overviewQuery = useAnalyticsOverviewQuery();
  const productivityQuery = useProductivityQuery(days);
  const progressQuery = useProgressListQuery({ limit: 50 });

  const overview = overviewQuery.data;
  const taskTitleById: Record<string, string> = {};
  if (overview) {
    for (const t of overview.overdue_tasks) {
      taskTitleById[t.id] = t.title;
    }
    for (const s of overview.today_sessions) {
      taskTitleById[s.task_id] = s.task_title;
    }
  }

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Progress &amp; Analytics</h1>
          <p className="mt-1 text-sm text-slate-600">
            Track goal completion, schedule adherence, and planned versus actual productivity.
          </p>
        </div>

        {overviewQuery.isLoading ? (
          <div className="flex justify-center py-12">
            <Spinner label="Loading analytics overview..." />
          </div>
        ) : overviewQuery.isError ? (
          <Alert
            variant="error"
            message={getApiErrorMessage(
              overviewQuery.error,
              "Unable to load analytics overview.",
            )}
          />
        ) : overview ? (
          <>
            <div className="grid gap-4 sm:grid-cols-3">
              <Card>
                <CardHeader className="pb-2">
                  <div className="flex items-center justify-between">
                    <CardTitle className="text-sm font-medium text-slate-600">
                      Goals Summary
                    </CardTitle>
                    <FolderKanban className="h-4 w-4 text-indigo-600" aria-hidden="true" />
                  </div>
                </CardHeader>
                <CardContent>
                  <p className="text-2xl font-bold text-slate-900">
                    {overview.goals.completed} / {overview.goals.total}
                  </p>
                  <p className="mt-1 text-xs text-slate-500">
                    {overview.goals.in_progress} in progress · {overview.goals.not_started} not
                    started
                  </p>
                </CardContent>
              </Card>

              <Card>
                <CardHeader className="pb-2">
                  <div className="flex items-center justify-between">
                    <CardTitle className="text-sm font-medium text-slate-600">
                      Milestone Progress
                    </CardTitle>
                    <Layers className="h-4 w-4 text-indigo-600" aria-hidden="true" />
                  </div>
                </CardHeader>
                <CardContent>
                  <p className="text-2xl font-bold text-slate-900">
                    {overview.milestones.completion_percentage.toFixed(1)}%
                  </p>
                  <p className="mt-1 text-xs text-slate-500">
                    {overview.milestones.completed} / {overview.milestones.active} active
                    milestones completed
                  </p>
                </CardContent>
              </Card>

              <Card>
                <CardHeader className="pb-2">
                  <div className="flex items-center justify-between">
                    <CardTitle className="text-sm font-medium text-slate-600">
                      Task Completion
                    </CardTitle>
                    <CheckSquare className="h-4 w-4 text-indigo-600" aria-hidden="true" />
                  </div>
                </CardHeader>
                <CardContent>
                  <p className="text-2xl font-bold text-slate-900">
                    {overview.tasks.completion_percentage.toFixed(1)}%
                  </p>
                  <p className="mt-1 text-xs text-slate-500">
                    {overview.tasks.completed} / {overview.tasks.active} active tasks ·{" "}
                    {overview.tasks.overdue} overdue
                  </p>
                </CardContent>
              </Card>
            </div>

            <div className="grid gap-6 lg:grid-cols-3">
              <div className="lg:col-span-2">
                <ProductivityChart
                  days={days}
                  onDaysChange={setDays}
                  data={productivityQuery.data}
                  isLoading={productivityQuery.isLoading}
                  errorMessage={
                    productivityQuery.isError
                      ? getApiErrorMessage(
                          productivityQuery.error,
                          "Unable to load productivity data.",
                        )
                      : null
                  }
                />
              </div>

              <AdherenceCard
                adherencePercentage={overview.schedule_adherence_percentage}
                totalActualMinutes={overview.total_actual_minutes}
                recentProgressCount={overview.recent_progress_count}
              />
            </div>

            <div className="grid gap-6 lg:grid-cols-2">
              <OverdueTasksList tasks={overview.overdue_tasks} />

              <Card>
                <CardHeader>
                  <CardTitle>Today&apos;s Scheduled Sessions</CardTitle>
                  <CardDescription>
                    Sessions planned for today in your local timezone
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  {overview.today_sessions.length === 0 ? (
                    <p className="py-6 text-center text-sm text-slate-500">
                      No sessions scheduled for today.
                    </p>
                  ) : (
                    <ul className="divide-y divide-slate-100">
                      {overview.today_sessions.map((session) => (
                        <li
                          key={session.id}
                          className="flex items-center justify-between gap-3 py-3 first:pt-0 last:pb-0"
                        >
                          <div className="min-w-0">
                            <p className="truncate text-sm font-medium text-slate-900">
                              {session.task_title}
                            </p>
                            <p className="text-xs text-slate-500">
                              {new Date(session.start_datetime).toLocaleTimeString([], {
                                hour: "2-digit",
                                minute: "2-digit",
                              })}{" "}
                              –{" "}
                              {new Date(session.end_datetime).toLocaleTimeString([], {
                                hour: "2-digit",
                                minute: "2-digit",
                              })}
                            </p>
                          </div>
                          <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium capitalize text-slate-700">
                            {session.status}
                          </span>
                        </li>
                      ))}
                    </ul>
                  )}
                </CardContent>
              </Card>
            </div>

            <ProgressHistoryPanel
              records={progressQuery.data?.items ?? []}
              taskTitleById={taskTitleById}
              isLoading={progressQuery.isLoading}
              errorMessage={
                progressQuery.isError
                  ? getApiErrorMessage(
                      progressQuery.error,
                      "Unable to load progress history.",
                    )
                  : null
              }
            />
          </>
        ) : null}
      </div>
    </AppShell>
  );
}
