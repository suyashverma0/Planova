interface MilestoneProgressProps {
  completedCount: number;
  activeCount: number;
  progressPercentage: number;
}

export function MilestoneProgress({
  completedCount,
  activeCount,
  progressPercentage,
}: MilestoneProgressProps) {
  return (
    <div className="space-y-2 rounded-lg border border-slate-200 bg-slate-50 p-4">
      <div className="flex items-center justify-between text-sm">
        <span className="font-medium text-slate-700">Goal Progress</span>
        <span className="font-semibold text-slate-900">
          {progressPercentage}% ({completedCount}/{activeCount} milestones)
        </span>
      </div>
      <div
        role="progressbar"
        aria-valuenow={progressPercentage}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-label="Goal milestone progress"
        className="h-2.5 w-full overflow-hidden rounded-full bg-slate-200"
      >
        <div
          className="h-full rounded-full bg-indigo-600 transition-all duration-200"
          style={{ width: `${progressPercentage}%` }}
        />
      </div>
    </div>
  );
}
