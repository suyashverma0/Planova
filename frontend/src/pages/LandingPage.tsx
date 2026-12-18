import { Link } from "react-router-dom";
import { ArrowRight, CalendarClock, CheckCircle2, Sparkles } from "lucide-react";

import { useAuth } from "@/features/auth/AuthContext";

export function LandingPage() {
  const { isAuthenticated } = useAuth();

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-4 sm:px-6">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-600 text-white">
              <Sparkles className="h-4 w-4" aria-hidden="true" />
            </div>
            <span className="text-lg font-semibold tracking-tight text-slate-900">
              Planova
            </span>
          </div>

          <div className="flex items-center gap-3">
            {isAuthenticated ? (
              <Link
                to="/dashboard"
                className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white shadow-sm hover:bg-indigo-700"
              >
                Go to Dashboard
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Link>
            ) : (
              <>
                <Link
                  to="/login"
                  className="rounded-lg px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-100"
                >
                  Sign in
                </Link>
                <Link
                  to="/register"
                  className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white shadow-sm hover:bg-indigo-700"
                >
                  Get started
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-24">
        <div className="max-w-2xl">
          <p className="text-xs font-semibold uppercase tracking-wider text-indigo-600">
            Intelligent Goal Planning
          </p>
          <h1 className="mt-3 text-3xl font-bold tracking-tight text-slate-900 sm:text-4xl">
            Turn ambitious goals into adaptive, realistic schedules.
          </h1>
          <p className="mt-4 text-base leading-relaxed text-slate-600">
            Describe what you want to achieve in plain language. Planova breaks large goals
            into milestones and tasks, optimizes your calendar around real availability, and
            adapts cleanly when your week changes.
          </p>

          <div className="mt-8 flex flex-wrap items-center gap-3">
            <Link
              to={isAuthenticated ? "/dashboard" : "/register"}
              className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-5 py-2.5 text-sm font-medium text-white shadow-sm hover:bg-indigo-700"
            >
              {isAuthenticated ? "Open Dashboard" : "Create free account"}
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>
            {!isAuthenticated && (
              <Link
                to="/login"
                className="rounded-lg border border-slate-300 bg-white px-5 py-2.5 text-sm font-medium text-slate-700 shadow-sm hover:bg-slate-50"
              >
                Sign in to existing account
              </Link>
            )}
          </div>
        </div>

        <section className="mt-16 grid gap-6 sm:grid-cols-3">
          <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
            <Sparkles className="h-5 w-5 text-indigo-600" aria-hidden="true" />
            <h2 className="mt-3 text-sm font-semibold text-slate-900">
              Natural-Language Understanding
            </h2>
            <p className="mt-1.5 text-sm text-slate-600">
              Extract deadlines, constraints, and priorities from plain text without tedious manual setup.
            </p>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
            <CalendarClock className="h-5 w-5 text-indigo-600" aria-hidden="true" />
            <h2 className="mt-3 text-sm font-semibold text-slate-900">
              Constraint-Based Scheduling
            </h2>
            <p className="mt-1.5 text-sm text-slate-600">
              Mathematical optimization respects task dependencies, daily capacity, and fixed commitments.
            </p>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
            <CheckCircle2 className="h-5 w-5 text-indigo-600" aria-hidden="true" />
            <h2 className="mt-3 text-sm font-semibold text-slate-900">
              Adaptive Replanning
            </h2>
            <p className="mt-1.5 text-sm text-slate-600">
              Missed a session? Planova preserves completed work and adjusts future slots with clear explanations.
            </p>
          </div>
        </section>
      </main>
    </div>
  );
}
