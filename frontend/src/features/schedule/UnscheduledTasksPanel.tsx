import { AlertTriangle } from "lucide-react";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/Card";
import type { UnscheduledTaskDiagnostic } from "@/types/schedule";

interface UnscheduledTasksPanelProps {
  unscheduled: UnscheduledTaskDiagnostic[];
}

export function UnscheduledTasksPanel({ unscheduled }: UnscheduledTasksPanelProps) {
  if (unscheduled.length === 0) return null;

  return (
    <Card className="border-amber-200 bg-amber-50/40">
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-amber-900">
          <AlertTriangle className="h-4 w-4 text-amber-600" aria-hidden="true" />
          Unscheduled Tasks ({unscheduled.length})
        </CardTitle>
        <CardDescription>
          These tasks could not fit into your current availability and constraint limits.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <ul className="space-y-2">
          {unscheduled.map((u) => (
            <li
              key={u.task_id}
              className="rounded-lg border border-amber-200 bg-white px-3.5 py-2.5 text-sm"
            >
              <p className="font-medium text-slate-900">{u.title}</p>
              <p className="mt-0.5 text-xs text-amber-800">{u.reason}</p>
            </li>
          ))}
        </ul>
      </CardContent>
    </Card>
  );
}
