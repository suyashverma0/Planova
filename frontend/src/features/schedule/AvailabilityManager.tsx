import { FormEvent, useState } from "react";
import { Clock, Plus, Trash2 } from "lucide-react";

import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { Spinner } from "@/components/ui/Spinner";
import {
  useAvailabilitiesQuery,
  useCreateAvailabilityMutation,
  useDeleteAvailabilityMutation,
} from "@/hooks/useSchedule";
import { getApiErrorMessage } from "@/services/api";

const WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

export function AvailabilityManager() {
  const [isRecurring, setIsRecurring] = useState(true);
  const [dayOfWeek, setDayOfWeek] = useState("0");
  const [specificDate, setSpecificDate] = useState("");
  const [startTime, setStartTime] = useState("09:00");
  const [endTime, setEndTime] = useState("12:00");
  const [isBlocked, setIsBlocked] = useState(false);
  const [label, setLabel] = useState("");
  const [formError, setFormError] = useState<string | null>(null);

  const { data, isLoading, isError, error } = useAvailabilitiesQuery();
  const createMutation = useCreateAvailabilityMutation();
  const deleteMutation = useDeleteAvailabilityMutation();

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setFormError(null);

    if (startTime >= endTime) {
      setFormError("End time must be after start time.");
      return;
    }
    if (!isRecurring && !specificDate) {
      setFormError("Please select a specific date for a one-time slot.");
      return;
    }

    try {
      await createMutation.mutateAsync({
        is_recurring: isRecurring,
        day_of_week: isRecurring ? Number(dayOfWeek) : null,
        specific_date: isRecurring ? null : specificDate,
        start_time: `${startTime}:00`,
        end_time: `${endTime}:00`,
        is_blocked: isBlocked,
        label: label.trim() || null,
      });
      setLabel("");
    } catch (err) {
      setFormError(getApiErrorMessage(err, "Failed to add availability slot."));
    }
  };

  const slots = data?.items ?? [];

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Clock className="h-4 w-4 text-indigo-600" aria-hidden="true" />
          Availability &amp; Commitments
        </CardTitle>
        <CardDescription>
          Define weekly study windows and blocked commitments for the scheduler.
        </CardDescription>
      </CardHeader>

      <CardContent className="space-y-5">
        <form onSubmit={handleSubmit} noValidate className="space-y-3 rounded-lg border border-slate-200 bg-slate-50 p-4">
          {formError && <Alert variant="error" message={formError} />}

          <div className="grid gap-3 sm:grid-cols-2">
            <div className="space-y-1.5">
              <label htmlFor="avail-type" className="block text-sm font-medium text-slate-700">
                Schedule type
              </label>
              <select
                id="avail-type"
                value={isRecurring ? "recurring" : "once"}
                onChange={(e) => setIsRecurring(e.target.value === "recurring")}
                className="block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
              >
                <option value="recurring">Weekly recurring</option>
                <option value="once">One-time date</option>
              </select>
            </div>

            {isRecurring ? (
              <div className="space-y-1.5">
                <label htmlFor="avail-weekday" className="block text-sm font-medium text-slate-700">
                  Day of week
                </label>
                <select
                  id="avail-weekday"
                  value={dayOfWeek}
                  onChange={(e) => setDayOfWeek(e.target.value)}
                  className="block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
                >
                  {WEEKDAYS.map((name, idx) => (
                    <option key={name} value={idx}>
                      {name}
                    </option>
                  ))}
                </select>
              </div>
            ) : (
              <Input
                label="Specific date"
                name="avail_date"
                type="date"
                value={specificDate}
                onChange={(e) => setSpecificDate(e.target.value)}
              />
            )}
          </div>

          <div className="grid gap-3 sm:grid-cols-3">
            <Input
              label="Start time"
              name="avail_start"
              type="time"
              value={startTime}
              onChange={(e) => setStartTime(e.target.value)}
            />
            <Input
              label="End time"
              name="avail_end"
              type="time"
              value={endTime}
              onChange={(e) => setEndTime(e.target.value)}
            />
            <div className="space-y-1.5">
              <label htmlFor="avail-kind" className="block text-sm font-medium text-slate-700">
                Window kind
              </label>
              <select
                id="avail-kind"
                value={isBlocked ? "blocked" : "available"}
                onChange={(e) => setIsBlocked(e.target.value === "blocked")}
                className="block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
              >
                <option value="available">Available study time</option>
                <option value="blocked">Blocked commitment</option>
              </select>
            </div>
          </div>

          <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
            <div className="flex-1">
              <Input
                label="Label (optional)"
                name="avail_label"
                placeholder="e.g., Morning Focus or College Lecture"
                value={label}
                onChange={(e) => setLabel(e.target.value)}
              />
            </div>
            <Button type="submit" isLoading={createMutation.isPending}>
              <Plus className="h-4 w-4" aria-hidden="true" />
              Add slot
            </Button>
          </div>
        </form>

        {isLoading ? (
          <Spinner label="Loading availability..." />
        ) : isError ? (
          <Alert
            variant="error"
            message={getApiErrorMessage(error, "Failed to load availability.")}
          />
        ) : slots.length === 0 ? (
          <p className="text-sm text-slate-500">
            No availability windows defined yet. Add at least one study window before generating a schedule.
          </p>
        ) : (
          <ul className="divide-y divide-slate-100">
            {slots.map((slot) => (
              <li key={slot.id} className="flex items-center justify-between gap-3 py-2.5">
                <div className="min-w-0 text-sm">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-medium text-slate-900">
                      {slot.is_recurring && slot.day_of_week !== null
                        ? WEEKDAYS[slot.day_of_week]
                        : slot.specific_date}
                    </span>
                    <span className="text-slate-600">
                      {slot.start_time.slice(0, 5)} – {slot.end_time.slice(0, 5)}
                    </span>
                    <span
                      className={`rounded-full px-2 py-0.5 text-xs font-medium ${
                        slot.is_blocked
                          ? "bg-rose-50 text-rose-700"
                          : "bg-emerald-50 text-emerald-700"
                      }`}
                    >
                      {slot.is_blocked ? "Blocked" : "Available"}
                    </span>
                    {slot.label && <span className="text-xs text-slate-500">({slot.label})</span>}
                  </div>
                </div>
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  aria-label={`Delete availability ${slot.label || slot.id}`}
                  disabled={deleteMutation.isPending}
                  onClick={() => deleteMutation.mutate(slot.id)}
                  className="text-rose-600 hover:bg-rose-50"
                >
                  <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                </Button>
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}
