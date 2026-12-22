import { useState } from "react";
import { useNavigate } from "react-router-dom";

import { AppShell } from "@/components/layout/AppShell";
import { Alert } from "@/components/ui/Alert";
import { GoalPromptForm } from "@/features/ai-planner/GoalPromptForm";
import { PlanPreviewEditor } from "@/features/ai-planner/PlanPreviewEditor";
import { useApprovePlanMutation, useParseGoalMutation } from "@/hooks/useAiPlanner";
import { getApiErrorMessage } from "@/services/api";
import type {
  GoalApproveRequest,
  GoalParseRequest,
  GoalParseResponse,
} from "@/types/aiPlanner";

function generateIdempotencyKey(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  return `ai-approve-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

export function AiPlannerPage() {
  const navigate = useNavigate();
  const [draft, setDraft] = useState<GoalParseResponse | null>(null);
  const [idempotencyKey, setIdempotencyKey] = useState<string>(() => generateIdempotencyKey());
  const [approvalSuccess, setApprovalSuccess] = useState<string | null>(null);

  const parseMutation = useParseGoalMutation();
  const approveMutation = useApprovePlanMutation();

  const handleGenerate = async (payload: GoalParseRequest) => {
    approveMutation.reset();
    setApprovalSuccess(null);
    try {
      const parsed = await parseMutation.mutateAsync(payload);
      setDraft(parsed);
      setIdempotencyKey(generateIdempotencyKey());
    } catch {
      // Surfaced via parseMutation.isError
    }
  };

  const handleApprove = async (payload: GoalApproveRequest) => {
    if (approveMutation.isPending) return;
    try {
      const saved = await approveMutation.mutateAsync({
        payload,
        idempotencyKey,
      });
      setApprovalSuccess(`Saved "${saved.goal.title}" with ${saved.tasks.length} tasks.`);
      navigate(`/goals/${saved.goal.id}`);
    } catch {
      // Surfaced via approveMutation.isError
    }
  };

  const handleDiscard = () => {
    approveMutation.reset();
    setDraft(null);
    setApprovalSuccess(null);
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">AI Goal Planner</h1>
          <p className="mt-1 text-sm text-slate-600">
            Turn a natural-language goal into a structured plan, edit every detail, and approve to
            save it to your workspace.
          </p>
        </div>

        {approvalSuccess && <Alert variant="success" message={approvalSuccess} />}

        <GoalPromptForm
          isParsing={parseMutation.isPending}
          errorMessage={
            parseMutation.isError
              ? getApiErrorMessage(
                  parseMutation.error,
                  "Unable to generate plan. Ensure local Ollama is running and try again.",
                )
              : null
          }
          onGenerate={handleGenerate}
        />

        {draft && (
          <PlanPreviewEditor
            key={idempotencyKey}
            draft={draft}
            isApproving={approveMutation.isPending}
            errorMessage={
              approveMutation.isError
                ? getApiErrorMessage(approveMutation.error, "Failed to save approved plan.")
                : null
            }
            onApprove={handleApprove}
            onDiscard={handleDiscard}
          />
        )}
      </div>
    </AppShell>
  );
}
