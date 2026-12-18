import { useState } from "react";
import { Flag, Plus } from "lucide-react";

import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/Card";
import { Spinner } from "@/components/ui/Spinner";
import { MilestoneCard } from "@/features/goals/MilestoneCard";
import {
  CreateMilestoneDialog,
  DeleteMilestoneDialog,
  EditMilestoneDialog,
} from "@/features/goals/MilestoneDialogs";
import { MilestoneProgress } from "@/features/goals/MilestoneProgress";
import {
  useCreateMilestoneMutation,
  useDeleteMilestoneMutation,
  useMilestonesQuery,
  useUpdateMilestoneMutation,
} from "@/hooks/useMilestones";
import { getApiErrorMessage } from "@/services/api";
import type { Goal } from "@/types/goal";
import type { Milestone, MilestoneCreateRequest, MilestoneStatus } from "@/types/milestone";

interface MilestoneListProps {
  goal: Goal;
}

export function MilestoneList({ goal }: MilestoneListProps) {
  const [isCreateOpen, setIsCreateOpen] = useState(false);
  const [editingMilestone, setEditingMilestone] = useState<Milestone | null>(null);
  const [deletingMilestone, setDeletingMilestone] = useState<Milestone | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const { data, isLoading, isError, error } = useMilestonesQuery(goal.id);
  const createMutation = useCreateMilestoneMutation(goal.id);
  const updateMutation = useUpdateMilestoneMutation(goal.id);
  const deleteMutation = useDeleteMilestoneMutation(goal.id);

  const handleCreate = async (values: MilestoneCreateRequest) => {
    setActionError(null);
    await createMutation.mutateAsync(values);
    setIsCreateOpen(false);
  };

  const handleEdit = async (values: MilestoneCreateRequest) => {
    if (!editingMilestone) return;
    setActionError(null);
    await updateMutation.mutateAsync({
      milestoneId: editingMilestone.id,
      payload: values,
    });
    setEditingMilestone(null);
  };

  const handleStatusChange = async (milestoneId: string, status: MilestoneStatus) => {
    setActionError(null);
    try {
      await updateMutation.mutateAsync({
        milestoneId,
        payload: { status },
      });
    } catch (err) {
      setActionError(getApiErrorMessage(err, "Failed to update milestone status."));
    }
  };

  const handleDelete = async () => {
    if (!deletingMilestone) return;
    setActionError(null);
    try {
      await deleteMutation.mutateAsync(deletingMilestone.id);
      setDeletingMilestone(null);
    } catch (err) {
      setActionError(getApiErrorMessage(err, "Failed to delete milestone."));
    }
  };

  const milestones = data?.items ?? [];

  return (
    <Card>
      <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <CardTitle className="flex items-center gap-2">
            <Flag className="h-4 w-4 text-indigo-600" aria-hidden="true" />
            Milestones
          </CardTitle>
          <CardDescription>
            Break this goal into ordered stages and track completion progress.
          </CardDescription>
        </div>

        <Button
          type="button"
          size="sm"
          onClick={() => {
            createMutation.reset();
            setIsCreateOpen(true);
          }}
        >
          <Plus className="h-4 w-4" aria-hidden="true" />
          Add milestone
        </Button>
      </CardHeader>

      <CardContent className="space-y-4">
        {actionError && <Alert variant="error" message={actionError} />}

        {isLoading ? (
          <div className="py-8">
            <Spinner label="Loading milestones..." />
          </div>
        ) : isError ? (
          <Alert
            variant="error"
            message={getApiErrorMessage(error, "Failed to load milestones.")}
          />
        ) : (
          <>
            <MilestoneProgress
              completedCount={data?.completed_count ?? 0}
              activeCount={data?.active_count ?? 0}
              progressPercentage={data?.progress_percentage ?? 0}
            />

            {milestones.length === 0 ? (
              <div className="rounded-lg border border-dashed border-slate-300 py-8 text-center">
                <p className="text-sm font-medium text-slate-900">No milestones yet</p>
                <p className="mt-1 text-xs text-slate-500">
                  Add your first milestone to start tracking progress toward this goal.
                </p>
              </div>
            ) : (
              <div className="space-y-3">
                {milestones.map((milestone) => (
                  <MilestoneCard
                    key={milestone.id}
                    milestone={milestone}
                    isUpdatingStatus={updateMutation.isPending}
                    onStatusChange={handleStatusChange}
                    onEdit={(ms) => {
                      updateMutation.reset();
                      setEditingMilestone(ms);
                    }}
                    onDelete={setDeletingMilestone}
                  />
                ))}
              </div>
            )}
          </>
        )}
      </CardContent>

      <CreateMilestoneDialog
        isOpen={isCreateOpen}
        goalStartDate={goal.start_date}
        goalTargetDeadline={goal.target_deadline}
        isSubmitting={createMutation.isPending}
        errorMessage={
          createMutation.isError
            ? getApiErrorMessage(createMutation.error, "Failed to create milestone.")
            : null
        }
        onSubmit={handleCreate}
        onClose={() => setIsCreateOpen(false)}
      />

      <EditMilestoneDialog
        milestone={editingMilestone}
        goalStartDate={goal.start_date}
        goalTargetDeadline={goal.target_deadline}
        isSubmitting={updateMutation.isPending}
        errorMessage={
          updateMutation.isError
            ? getApiErrorMessage(updateMutation.error, "Failed to update milestone.")
            : null
        }
        onSubmit={handleEdit}
        onClose={() => setEditingMilestone(null)}
      />

      <DeleteMilestoneDialog
        milestone={deletingMilestone}
        isDeleting={deleteMutation.isPending}
        onConfirm={handleDelete}
        onClose={() => setDeletingMilestone(null)}
      />
    </Card>
  );
}
