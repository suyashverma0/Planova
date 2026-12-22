import { FormEvent, useState } from "react";
import { Sparkles, Wand2 } from "lucide-react";

import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import type { GoalParseRequest } from "@/types/aiPlanner";

interface GoalPromptFormProps {
  isParsing: boolean;
  errorMessage?: string | null;
  onGenerate: (payload: GoalParseRequest) => void;
}

const EXAMPLE_PROMPTS = [
  "I want to prepare for a Data Analyst job in 3 months. I can study 3 hours daily. I want to learn SQL, Excel, Power BI and Python.",
  "I want to prepare for NIMCET in six months. I can study four hours daily. Mathematics is my weakest subject, and I want to complete the syllabus two weeks before the exam.",
  "I want to build a production FastAPI and PostgreSQL portfolio project in 30 days spending 2 hours every evening.",
];

export function GoalPromptForm({
  isParsing,
  errorMessage,
  onGenerate,
}: GoalPromptFormProps) {
  const [prompt, setPrompt] = useState("");
  const [availabilityHint, setAvailabilityHint] = useState("");
  const [preferredStartDate, setPreferredStartDate] = useState("");
  const [validationError, setValidationError] = useState<string | null>(null);

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault();
    if (isParsing) return;

    const trimmed = prompt.trim();
    if (trimmed.length < 10) {
      setValidationError("Please describe your goal in at least 10 characters.");
      return;
    }

    setValidationError(null);
    onGenerate({
      prompt: trimmed,
      availability_hint: availabilityHint.trim() || null,
      preferred_start_date: preferredStartDate || null,
    });
  };

  return (
    <section className="rounded-2xl border border-slate-800 bg-slate-950 p-6 text-slate-100 shadow-lg">
      <div className="mb-5 flex items-start gap-3">
        <span className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-indigo-500/20 text-indigo-300 ring-1 ring-indigo-500/30">
          <Sparkles className="h-5 w-5" aria-hidden="true" />
        </span>
        <div>
          <h2 className="text-lg font-semibold text-white">
            Describe Your Goal in Natural Language
          </h2>
          <p className="mt-1 text-sm text-slate-400">
            Local Ollama (<code className="text-indigo-300">llama3.2</code>) decomposes your goal
            into an editable draft of milestones, tasks, durations, and dependencies. Nothing is
            saved until you approve.
          </p>
        </div>
      </div>

      <form onSubmit={handleSubmit} className="space-y-4">
        {(validationError || errorMessage) && (
          <Alert variant="error" message={validationError ?? errorMessage!} />
        )}

        <div className="space-y-1.5">
          <label htmlFor="ai-goal-prompt" className="block text-sm font-medium text-slate-200">
            Goal description
          </label>
          <textarea
            id="ai-goal-prompt"
            rows={4}
            maxLength={2000}
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            placeholder="e.g., I want to prepare for a Data Analyst job in 3 months. I can study 3 hours daily..."
            className="block w-full rounded-xl border border-slate-700 bg-slate-900 px-3.5 py-2.5 text-sm text-slate-100 placeholder:text-slate-500 focus:border-indigo-400 focus:outline-none focus:ring-2 focus:ring-indigo-500/40"
          />
          <p className="text-xs text-slate-400">
            Include your timeline, daily study/work hours, priorities, or weak areas for better
            estimates.
          </p>
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <div className="space-y-1.5">
            <label
              htmlFor="ai-availability-hint"
              className="block text-sm font-medium text-slate-200"
            >
              Availability context (optional)
            </label>
            <input
              id="ai-availability-hint"
              type="text"
              maxLength={500}
              value={availabilityHint}
              onChange={(e) => setAvailabilityHint(e.target.value)}
              placeholder="e.g., 3 hours daily on weekday evenings"
              className="block w-full rounded-xl border border-slate-700 bg-slate-900 px-3.5 py-2 text-sm text-slate-100 placeholder:text-slate-500 focus:border-indigo-400 focus:outline-none focus:ring-2 focus:ring-indigo-500/40"
            />
          </div>

          <div className="space-y-1.5">
            <label
              htmlFor="ai-preferred-start"
              className="block text-sm font-medium text-slate-200"
            >
              Preferred start date (optional)
            </label>
            <input
              id="ai-preferred-start"
              type="date"
              value={preferredStartDate}
              onChange={(e) => setPreferredStartDate(e.target.value)}
              className="block w-full rounded-xl border border-slate-700 bg-slate-900 px-3.5 py-2 text-sm text-slate-100 focus:border-indigo-400 focus:outline-none focus:ring-2 focus:ring-indigo-500/40"
            />
          </div>
        </div>

        <div className="space-y-2">
          <p className="text-xs font-medium uppercase tracking-wider text-slate-400">
            Example prompts
          </p>
          <div className="flex flex-wrap gap-2">
            {EXAMPLE_PROMPTS.map((example, idx) => (
              <button
                key={example}
                type="button"
                onClick={() => {
                  setPrompt(example);
                  setValidationError(null);
                }}
                className="rounded-lg border border-slate-700 bg-slate-900/80 px-3 py-1.5 text-left text-xs text-slate-300 transition-colors hover:border-indigo-500/60 hover:bg-slate-800 hover:text-white"
              >
                Example {idx + 1}
              </button>
            ))}
          </div>
        </div>

        <div className="flex items-center justify-end pt-2">
          <Button type="submit" isLoading={isParsing} disabled={isParsing}>
            <Wand2 className="h-4 w-4" aria-hidden="true" />
            {isParsing ? "Generating Plan..." : "Generate Plan"}
          </Button>
        </div>
      </form>
    </section>
  );
}
