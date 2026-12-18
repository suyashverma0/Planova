import { Link, useNavigate } from "react-router-dom";
import { ArrowLeft } from "lucide-react";

import { AppShell } from "@/components/layout/AppShell";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/Card";
import { CreateGoalForm } from "@/features/goals/GoalForm";
import { useCreateGoalMutation } from "@/hooks/useGoals";
import { getApiErrorMessage } from "@/services/api";
import type { GoalCreateRequest } from "@/types/goal";

export function CreateGoalPage() {
  const navigate = useNavigate();
  const createMutation = useCreateGoalMutation();

  const handleCreate = async (values: GoalCreateRequest) => {
    const created = await createMutation.mutateAsync(values);
    navigate(`/goals/${created.id}`, { replace: true });
  };

  return (
    <AppShell>
      <div className="mx-auto max-w-2xl space-y-6">
        <Link
          to="/goals"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-slate-900"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          Back to goals
        </Link>

        <Card>
          <CardHeader>
            <CardTitle>Create a new goal</CardTitle>
            <CardDescription>
              Set your target outcome, priority, and timeline.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <CreateGoalForm
              isSubmitting={createMutation.isPending}
              errorMessage={
                createMutation.isError
                  ? getApiErrorMessage(createMutation.error, "Failed to create goal.")
                  : null
              }
              onSubmit={handleCreate}
              onCancel={() => navigate("/goals")}
            />
          </CardContent>
        </Card>
      </div>
    </AppShell>
  );
}
