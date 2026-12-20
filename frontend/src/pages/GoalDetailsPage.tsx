import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, Calendar, Clock, Folder, Pencil, Trash2 } from "lucide-react";

import { AppShell } from "@/components/layout/AppShell";
import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { Spinner } from "@/components/ui/Spinner";
import { DeleteGoalDialog } from "@/features/goals/DeleteGoalDialog";
import { GoalPriorityBadge, GoalStatusBadge } from "@/features/goals/GoalBadges";
import { EditGoalForm } from "@/features/goals/GoalForm";
import { MilestoneList } from "@/features/goals/MilestoneList";
import { TaskSection } from "@/features/tasks/TaskSection";
import { useDeleteGoalMutation, useGoalQuery, useUpdateGoalMutation } from "@/hooks/useGoals";
import { getApiErrorMessage } from "@/services/api";
import type { GoalCreateRequest } from "@/types/goal";

export function GoalDetailsPage() {
  const { goalId = "" } = useParams<{ goalId: string }>();
  const navigate = useNavigate();

  const [isEditing, setIsEditing] = useState(false);
  const [isDeleteOpen, setIsDeleteOpen] = useState(false);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  const { data: goal, isLoading, isError, error } = useGoalQuery(goalId);
  const updateMutation = useUpdateGoalMutation(goalId);
  const deleteMutation = useDeleteGoalMutation();

  const handleUpdate = async (values: GoalCreateRequest) => {
    await updateMutation.mutateAsync(values);
    setIsEditing(false);
    setSuccessMessage("Goal updated successfully.");
  };

  const handleDelete = async () => {
    await deleteMutation.mutateAsync(goalId);
    navigate("/goals", { replace: true });
  };

  return (
    <AppShell>
      <div className="mx-auto max-w-3xl space-y-6">
        <Link
          to="/goals"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-slate-900"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          Back to goals
        </Link>

        {isLoading ? (
          <div className="py-12">
            <Spinner label="Loading goal details..." />
          </div>
        ) : isError || !goal ? (
          <Alert
            variant="error"
            message={getApiErrorMessage(error, "Goal not found or inaccessible.")}
          />
        ) : (
          <>
            {successMessage && <Alert variant="success" message={successMessage} />}
            {deleteMutation.isError && (
              <Alert
                variant="error"
                message={getApiErrorMessage(deleteMutation.error, "Failed to delete goal.")}
              />
            )}

            <Card>
              <CardHeader className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="inline-flex items-center gap-1 text-xs font-medium text-slate-500">
                      <Folder className="h-3.5 w-3.5" aria-hidden="true" />
                      {goal.category}
                    </span>
                    <GoalPriorityBadge priority={goal.priority} />
                    <GoalStatusBadge status={goal.status} />
                  </div>
                  <CardTitle className="mt-2 text-xl">{goal.title}</CardTitle>
                </div>

                {!isEditing && (
                  <div className="flex items-center gap-2">
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() => {
                        setSuccessMessage(null);
                        setIsEditing(true);
                      }}
                    >
                      <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
                      Edit
                    </Button>
                    <Button
                      variant="danger"
                      size="sm"
                      onClick={() => setIsDeleteOpen(true)}
                    >
                      <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                      Delete
                    </Button>
                  </div>
                )}
              </CardHeader>

              <CardContent>
                {isEditing ? (
                  <EditGoalForm
                    goal={goal}
                    isSubmitting={updateMutation.isPending}
                    errorMessage={
                      updateMutation.isError
                        ? getApiErrorMessage(updateMutation.error, "Failed to update goal.")
                        : null
                    }
                    onSubmit={handleUpdate}
                    onCancel={() => setIsEditing(false)}
                  />
                ) : (
                  <div className="space-y-6">
                    <div>
                      <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                        Description
                      </h3>
                      <p className="mt-1.5 text-sm leading-relaxed text-slate-700">
                        {goal.description || "No description provided."}
                      </p>
                    </div>

                    <div className="grid gap-4 border-t border-slate-100 pt-4 sm:grid-cols-2">
                      <div className="flex items-center gap-2.5 text-sm text-slate-600">
                        <Calendar className="h-4 w-4 text-slate-400" aria-hidden="true" />
                        <span>
                          <strong className="font-medium text-slate-900">Start date:</strong>{" "}
                          {goal.start_date ?? "Not set"}
                        </span>
                      </div>
                      <div className="flex items-center gap-2.5 text-sm text-slate-600">
                        <Calendar className="h-4 w-4 text-slate-400" aria-hidden="true" />
                        <span>
                          <strong className="font-medium text-slate-900">Target date:</strong>{" "}
                          {goal.target_deadline ?? "Not set"}
                        </span>
                      </div>
                      <div className="flex items-center gap-2.5 text-xs text-slate-500">
                        <Clock className="h-3.5 w-3.5 text-slate-400" aria-hidden="true" />
                        <span>Created: {new Date(goal.created_at).toLocaleString()}</span>
                      </div>
                      <div className="flex items-center gap-2.5 text-xs text-slate-500">
                        <Clock className="h-3.5 w-3.5 text-slate-400" aria-hidden="true" />
                        <span>Updated: {new Date(goal.updated_at).toLocaleString()}</span>
                      </div>
                    </div>
                  </div>
                )}
              </CardContent>
            </Card>

            <DeleteGoalDialog
              goalTitle={goal.title}
              isOpen={isDeleteOpen}
              isDeleting={deleteMutation.isPending}
              onConfirm={handleDelete}
              onCancel={() => setIsDeleteOpen(false)}
            />

            <MilestoneList goal={goal} />

            <TaskSection goal={goal} />
          </>
        )}
      </div>
    </AppShell>
  );
}
