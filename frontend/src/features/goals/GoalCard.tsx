import { Link } from "react-router-dom";
import { Calendar, Folder, ArrowRight } from "lucide-react";

import { Card, CardContent } from "@/components/ui/Card";
import { GoalPriorityBadge, GoalStatusBadge } from "@/features/goals/GoalBadges";
import type { Goal } from "@/types/goal";

interface GoalCardProps {
  goal: Goal;
}

export function GoalCard({ goal }: GoalCardProps) {
  return (
    <Card className="transition-colors hover:border-slate-300">
      <CardContent className="flex flex-col justify-between gap-4 p-5">
        <div>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="inline-flex items-center gap-1 text-xs font-medium text-slate-500">
              <Folder className="h-3.5 w-3.5" aria-hidden="true" />
              {goal.category}
            </span>
            <div className="flex items-center gap-1.5">
              <GoalPriorityBadge priority={goal.priority} />
              <GoalStatusBadge status={goal.status} />
            </div>
          </div>

          <h3 className="mt-2.5 text-base font-semibold text-slate-900">
            <Link to={`/goals/${goal.id}`} className="hover:text-indigo-600">
              {goal.title}
            </Link>
          </h3>

          {goal.description && (
            <p className="mt-1.5 line-clamp-2 text-sm text-slate-600">{goal.description}</p>
          )}
        </div>

        <div className="flex items-center justify-between border-t border-slate-100 pt-3 text-xs text-slate-500">
          <span className="inline-flex items-center gap-1.5">
            <Calendar className="h-3.5 w-3.5" aria-hidden="true" />
            {goal.target_deadline ? `Target: ${goal.target_deadline}` : "No target date"}
          </span>

          <Link
            to={`/goals/${goal.id}`}
            className="inline-flex items-center gap-1 font-medium text-indigo-600 hover:text-indigo-500"
          >
            View details
            <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
          </Link>
        </div>
      </CardContent>
    </Card>
  );
}
