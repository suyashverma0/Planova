import { Link } from "react-router-dom";
import { ArrowRight, Clock, Globe, Mail, Plus, Target } from "lucide-react";

import { AppShell } from "@/components/layout/AppShell";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/Card";
import { Spinner } from "@/components/ui/Spinner";
import { useAuth } from "@/features/auth/AuthContext";
import { GoalPriorityBadge, GoalStatusBadge } from "@/features/goals/GoalBadges";
import { useGoalsQuery } from "@/hooks/useGoals";

function formatDailyCapacity(minutes: number): string {
  const hours = Math.floor(minutes / 60);
  const mins = minutes % 60;
  if (mins === 0) return `${hours}h / day`;
  return `${hours}h ${mins}m / day`;
}

export function DashboardPage() {
  const { user } = useAuth();
  const { data: goalsData, isLoading: goalsLoading } = useGoalsQuery();

  if (!user) {
    return null;
  }

  const goals = goalsData?.items ?? [];

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-slate-900">
              Welcome, {user.full_name}
            </h1>
            <p className="mt-1 text-sm text-slate-600">
              Your Planova workspace is authenticated and connected to your profile.
            </p>
          </div>
          <Link
            to="/goals/new"
            className="inline-flex items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white shadow-sm hover:bg-indigo-700"
          >
            <Plus className="h-4 w-4" aria-hidden="true" />
            New goal
          </Link>
        </div>

        <div className="grid gap-4 sm:grid-cols-3">
          <Card>
            <CardContent className="flex items-center gap-3 p-5">
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600">
                <Mail className="h-5 w-5" aria-hidden="true" />
              </div>
              <div className="min-w-0">
                <p className="text-xs font-medium text-slate-500">Account Email</p>
                <p className="truncate text-sm font-semibold text-slate-900">{user.email}</p>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardContent className="flex items-center gap-3 p-5">
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600">
                <Globe className="h-5 w-5" aria-hidden="true" />
              </div>
              <div>
                <p className="text-xs font-medium text-slate-500">Timezone</p>
                <p className="text-sm font-semibold text-slate-900">{user.timezone}</p>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardContent className="flex items-center gap-3 p-5">
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600">
                <Clock className="h-5 w-5" aria-hidden="true" />
              </div>
              <div>
                <p className="text-xs font-medium text-slate-500">Daily Capacity</p>
                <p className="text-sm font-semibold text-slate-900">
                  {formatDailyCapacity(user.daily_max_minutes)}
                </p>
              </div>
            </CardContent>
          </Card>
        </div>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <div>
              <CardTitle className="flex items-center gap-2">
                <Target className="h-4 w-4 text-indigo-600" aria-hidden="true" />
                Your Goals ({goalsData?.total ?? 0})
              </CardTitle>
              <CardDescription>
                Manage your active goals and open details to edit or track progress.
              </CardDescription>
            </div>
            <Link
              to="/goals"
              className="inline-flex items-center gap-1 text-sm font-medium text-indigo-600 hover:text-indigo-500"
            >
              View all
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>
          </CardHeader>
          <CardContent>
            {goalsLoading ? (
              <Spinner label="Loading goals..." />
            ) : goals.length === 0 ? (
              <p className="text-sm text-slate-600">
                No goals created yet.{" "}
                <Link to="/goals/new" className="font-medium text-indigo-600 hover:text-indigo-500">
                  Create your first goal
                </Link>
                .
              </p>
            ) : (
              <ul className="divide-y divide-slate-100">
                {goals.slice(0, 5).map((goal) => (
                  <li key={goal.id} className="flex items-center justify-between gap-4 py-3 first:pt-0 last:pb-0">
                    <div className="min-w-0">
                      <Link
                        to={`/goals/${goal.id}`}
                        className="truncate text-sm font-medium text-slate-900 hover:text-indigo-600"
                      >
                        {goal.title}
                      </Link>
                      <p className="text-xs text-slate-500">
                        {goal.category}
                        {goal.target_deadline ? ` • Target: ${goal.target_deadline}` : ""}
                      </p>
                    </div>
                    <div className="flex shrink-0 items-center gap-1.5">
                      <GoalPriorityBadge priority={goal.priority} />
                      <GoalStatusBadge status={goal.status} />
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>
      </div>
    </AppShell>
  );
}
