import dayGridPlugin from "@fullcalendar/daygrid";
import interactionPlugin from "@fullcalendar/interaction";
import FullCalendar from "@fullcalendar/react";
import timeGridPlugin from "@fullcalendar/timegrid";

import type { ScheduleItem } from "@/types/schedule";
import type { TaskPriority } from "@/types/task";

interface ScheduleCalendarProps {
  items: ScheduleItem[];
  onSelectItem: (item: ScheduleItem) => void;
}

const PRIORITY_COLORS: Record<TaskPriority, { bg: string; border: string }> = {
  1: { bg: "#64748b", border: "#475569" },
  2: { bg: "#3b82f6", border: "#2563eb" },
  3: { bg: "#6366f1", border: "#4f46e5" },
  4: { bg: "#f59e0b", border: "#d97706" },
  5: { bg: "#e11d48", border: "#be123c" },
};

export function ScheduleCalendar({ items, onSelectItem }: ScheduleCalendarProps) {
  const events = items.map((item) => {
    const palette = PRIORITY_COLORS[item.task_priority] ?? PRIORITY_COLORS[3];
    const prefix = item.is_locked ? "🔒 " : "";
    return {
      id: item.id,
      title: `${prefix}${item.task_title}`,
      start: item.start_datetime,
      end: item.end_datetime,
      backgroundColor: item.status === "completed" ? "#10b981" : palette.bg,
      borderColor: item.status === "completed" ? "#059669" : palette.border,
      extendedProps: { scheduleItem: item },
    };
  });

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
      <FullCalendar
        plugins={[dayGridPlugin, timeGridPlugin, interactionPlugin]}
        initialView="timeGridWeek"
        headerToolbar={{
          left: "prev,next today",
          center: "title",
          right: "dayGridMonth,timeGridWeek,timeGridDay",
        }}
        events={events}
        height="auto"
        nowIndicator
        allDaySlot={false}
        eventClick={(info) => {
          const item = info.event.extendedProps?.scheduleItem as ScheduleItem | undefined;
          if (item) {
            onSelectItem(item);
          }
        }}
      />
    </div>
  );
}
