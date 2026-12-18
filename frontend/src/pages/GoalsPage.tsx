import { useState } from "react";
import { Link } from "react-router-dom";
import { Plus, Search, Target } from "lucide-react";

import { AppShell } from "@/components/layout/AppShell";
import { Alert } from "@/components/ui/Alert";
import { Card, CardContent } from "@/components/ui/Card";
import { Spinner } from "@/components/ui/Spinner";
import { GoalCard } from "@/features/goals/GoalCard";
import { useGoalsQuery } from "@/hooks/useGoals";
import { getApiErrorMessage } from "@/services/api";
import type { GoalStatus } from "@/types/goal";

export function GoalsPage() {
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<GoalStatus | "">("");

  const { data, isLoading, isError, error } = useGoalsQuery({
    search,
    status: statusFilter,
  });

  const goals = data?.items ?? [];

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-slate-900">Goals</h1>
            <p className="mt-1 text-sm text-slate-600">
              Create and manage your personal, academic, and career goals.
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

        <div className="flex flex-col gap-3 sm:flex-row">
          <div className="relative flex-1">
            <Search
              className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400"
              aria-hidden="true"
            />
            <input
              type="search"
              aria-label="Search goals"
              placeholder="Search by title, category, or description..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="block w-full rounded-lg border border-slate-300 bg-white py-2 pl-9 pr-3 text-sm text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
            />
          </div>

          <select
            aria-label="Filter goals by status"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value as GoalStatus | "")}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
          >
            <option value="">All statuses</option>
            <option value="not_started">Not Started</option>
            <option value="in_progress">In Progress</option>
            <option value="completed">Completed</option>
            <option value="cancelled">Cancelled</option>
          </select>
        </div>

        {isLoading ? (
          <div className="py-12">
            <Spinner label="Loading your goals..." />
          </div>
        ) : isError ? (
          <Alert variant="error" message={getApiErrorMessage(error, "Failed to load goals.")} />
        ) : goals.length === 0 ? (
          <Card>
            <CardContent className="flex flex-col items-center justify-center py-12 text-center">
              <div className="flex h-12 w-12 items-center justify-center rounded-full bg-indigo-50 text-indigo-600">
                <Target className="h-6 w-6" aria-hidden="true" />
              </div>
              <h2 className="mt-4 text-base font-semibold text-slate-900">
                {search || statusFilter ? "No matching goals" : "No goals yet"}
              </h2>
              <p className="mt-1 max-w-sm text-sm text-slate-600">
                {search || statusFilter
                  ? "Try clearing your search or status filter to see all goals."
                  : "Define your first goal to start organizing milestones and schedules."}
              </p>
              {!search && !statusFilter && (
                <Link
                  to="/goals/new"
                  className="mt-5 inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white shadow-sm hover:bg-indigo-700"
                >
                  <Plus className="h-4 w-4" aria-hidden="true" />
                  Create your first goal
                </Link>
              )}
            </CardContent>
          </Card>
        ) : (
          <div className="grid gap-4 sm:grid-cols-2">
            {goals.map((goal) => (
              <GoalCard key={goal.id} goal={goal} />
            ))}
          </div>
        )}
      </div>
    </AppShell>
  );
}
