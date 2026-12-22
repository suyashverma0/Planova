import { useState } from "react";
import { CalendarClock, RefreshCw } from "lucide-react";

import { AppShell } from "@/components/layout/AppShell";
import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { Card, CardContent } from "@/components/ui/Card";
import { Spinner } from "@/components/ui/Spinner";
import { AdaptScheduleBanner } from "@/features/schedule/AdaptScheduleBanner";
import { AvailabilityManager } from "@/features/schedule/AvailabilityManager";
import { ProgressLogModal } from "@/features/progress/ProgressLogModal";
import { ScheduleCalendar } from "@/features/schedule/ScheduleCalendar";
import { ScheduleItemModal } from "@/features/schedule/ScheduleItemModal";
import { ScheduleVersionHistory } from "@/features/schedule/ScheduleVersionHistory";
import { UnscheduledTasksPanel } from "@/features/schedule/UnscheduledTasksPanel";
import {
  useActiveScheduleQuery,
  useAdaptScheduleMutation,
  useGenerateScheduleMutation,
  useScheduleVersionsQuery,
  useUpdateScheduleItemMutation,
} from "@/hooks/useSchedule";
import { getApiErrorMessage } from "@/services/api";
import type { ScheduleItem, ScheduleItemUpdateRequest } from "@/types/schedule";

export function SchedulePage() {
  const [horizonDays, setHorizonDays] = useState("14");
  const [selectedItem, setSelectedItem] = useState<ScheduleItem | null>(null);
  const [loggingItem, setLoggingItem] = useState<ScheduleItem | null>(null);
  const [progressSuccess, setProgressSuccess] = useState<string | null>(null);

  const { data: schedule, isLoading, isError, error } = useActiveScheduleQuery();
  const versionsQuery = useScheduleVersionsQuery();
  const generateMutation = useGenerateScheduleMutation();
  const adaptMutation = useAdaptScheduleMutation();
  const updateItemMutation = useUpdateScheduleItemMutation();

  const handleGenerate = () => {
    generateMutation.reset();
    adaptMutation.reset();
    generateMutation.mutate({
      horizon_days: Number(horizonDays) || 14,
    });
  };

  const handleAdapt = () => {
    adaptMutation.reset();
    generateMutation.reset();
    adaptMutation.mutate({
      horizon_days: Number(horizonDays) || 14,
    });
  };

  const handleUpdateItem = async (itemId: string, payload: ScheduleItemUpdateRequest) => {
    await updateItemMutation.mutateAsync({ itemId, payload });
    setSelectedItem(null);
  };

  const items = schedule?.items ?? [];
  const unscheduled = schedule?.unscheduled ?? [];

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-slate-900">Schedule</h1>
            <p className="mt-1 text-sm text-slate-600">
              Generate an optimized schedule from your tasks, dependencies, and availability.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <select
              aria-label="Planning horizon"
              value={horizonDays}
              onChange={(e) => setHorizonDays(e.target.value)}
              className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
            >
              <option value="7">Next 7 days</option>
              <option value="14">Next 14 days</option>
              <option value="30">Next 30 days</option>
            </select>

            <Button
              type="button"
              isLoading={generateMutation.isPending}
              onClick={handleGenerate}
            >
              <RefreshCw className="h-4 w-4" aria-hidden="true" />
              Generate schedule
            </Button>
          </div>
        </div>

        {generateMutation.isError && (
          <Alert
            variant="error"
            message={getApiErrorMessage(
              generateMutation.error,
              "Unable to generate a feasible schedule."
            )}
          />
        )}

        {progressSuccess && <Alert variant="success" message={progressSuccess} />}

        {schedule?.active_version && (
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-indigo-100 bg-indigo-50/70 px-4 py-2.5 text-xs text-indigo-900">
            <span>
              <strong>Version {schedule.active_version.version_number}</strong> •{" "}
              {schedule.active_version.change_summary}
            </span>
            <span className="text-indigo-700">
              Generated {new Date(schedule.active_version.created_at).toLocaleString()}
            </span>
          </div>
        )}

        {isLoading ? (
          <div className="py-12">
            <Spinner label="Loading your schedule..." />
          </div>
        ) : isError ? (
          <Alert
            variant="error"
            message={getApiErrorMessage(error, "Failed to load active schedule.")}
          />
        ) : items.length === 0 ? (
          <Card>
            <CardContent className="flex flex-col items-center justify-center py-12 text-center">
              <div className="flex h-12 w-12 items-center justify-center rounded-full bg-indigo-50 text-indigo-600">
                <CalendarClock className="h-6 w-6" aria-hidden="true" />
              </div>
              <h2 className="mt-4 text-base font-semibold text-slate-900">
                No scheduled sessions yet
              </h2>
              <p className="mt-1 max-w-md text-sm text-slate-600">
                Add your weekly availability below and click <strong>Generate schedule</strong> to
                let OR-Tools place your tasks into optimal time slots.
              </p>
            </CardContent>
          </Card>
        ) : (
          <ScheduleCalendar
            items={items}
            onSelectItem={(item) => {
              updateItemMutation.reset();
              setSelectedItem(item);
            }}
          />
        )}

        <AdaptScheduleBanner
          activeVersion={schedule?.active_version ?? null}
          isAdapting={adaptMutation.isPending}
          errorMessage={
            adaptMutation.isError
              ? getApiErrorMessage(
                  adaptMutation.error,
                  "Unable to adapt schedule.",
                )
              : null
          }
          successMessage={
            adaptMutation.isSuccess
              ? "Schedule adapted based on your latest task progress."
              : null
          }
          onAdapt={handleAdapt}
        />

        <UnscheduledTasksPanel unscheduled={unscheduled} />

        <AvailabilityManager />

        <ScheduleVersionHistory
          versions={versionsQuery.data?.items ?? []}
          activeVersionId={versionsQuery.data?.active_version_id ?? null}
          isLoading={versionsQuery.isLoading}
          errorMessage={
            versionsQuery.isError
              ? getApiErrorMessage(
                  versionsQuery.error,
                  "Failed to load schedule version history.",
                )
              : null
          }
        />

        <ScheduleItemModal
          key={selectedItem?.id ?? "none"}
          item={selectedItem}
          isSubmitting={updateItemMutation.isPending}
          errorMessage={
            updateItemMutation.isError
              ? getApiErrorMessage(updateItemMutation.error, "Failed to update schedule item.")
              : null
          }
          onUpdate={handleUpdateItem}
          onLogProgress={(item) => {
            setSelectedItem(null);
            setProgressSuccess(null);
            setLoggingItem(item);
          }}
          onClose={() => setSelectedItem(null)}
        />

        {loggingItem && (
          <ProgressLogModal
            key={loggingItem.id}
            isOpen={Boolean(loggingItem)}
            taskId={loggingItem.task_id}
            taskTitle={loggingItem.task_title}
            scheduleItemId={loggingItem.id}
            defaultMinutes={Math.max(
              15,
              Math.round(
                (new Date(loggingItem.end_datetime).getTime() -
                  new Date(loggingItem.start_datetime).getTime()) /
                  60000,
              ),
            )}
            onSuccess={(record) => {
              setProgressSuccess(
                `Progress recorded (${record.event_type}, ${record.actual_minutes}m) for ${loggingItem.task_title}.`,
              );
            }}
            onClose={() => setLoggingItem(null)}
          />
        )}
      </div>
    </AppShell>
  );
}
