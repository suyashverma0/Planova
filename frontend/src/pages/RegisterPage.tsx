import { FormEvent, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Sparkles } from "lucide-react";

import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { Card, CardContent } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { useAuth } from "@/features/auth/AuthContext";
import { getApiErrorMessage } from "@/services/api";

interface FieldErrors {
  full_name?: string;
  email?: string;
  password?: string;
  daily_hours?: string;
}

const EMAIL_REGEX = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

function getBrowserTimezone(): string {
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
  } catch {
    return "UTC";
  }
}

export function RegisterPage() {
  const { register } = useAuth();
  const navigate = useNavigate();

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [timezone, setTimezone] = useState(getBrowserTimezone);
  const [dailyHours, setDailyHours] = useState("4");
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const validate = (): boolean => {
    const errors: FieldErrors = {};
    if (!fullName.trim()) {
      errors.full_name = "Full name is required.";
    }
    if (!email.trim() || !EMAIL_REGEX.test(email.trim())) {
      errors.email = "Please enter a valid email address.";
    }
    if (password.length < 8) {
      errors.password = "Password must be at least 8 characters.";
    } else if (password.length > 72) {
      errors.password = "Password must be 72 characters or fewer.";
    }

    const hoursNum = Number(dailyHours);
    if (Number.isNaN(hoursNum) || hoursNum < 0.5 || hoursNum > 16) {
      errors.daily_hours = "Daily study capacity must be between 0.5 and 16 hours.";
    }

    setFieldErrors(errors);
    return Object.keys(errors).length === 0;
  };

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setFormError(null);
    if (!validate()) return;

    setIsSubmitting(true);
    try {
      await register({
        full_name: fullName.trim(),
        email: email.trim(),
        password,
        timezone: timezone.trim() || "UTC",
        daily_max_minutes: Math.round(Number(dailyHours) * 60),
      });
      navigate("/dashboard", { replace: true });
    } catch (error) {
      setFormError(getApiErrorMessage(error, "Unable to create account. Please try again."));
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col justify-center bg-slate-50 px-4 py-12 sm:px-6">
      <div className="mx-auto w-full max-w-md">
        <div className="mb-6 text-center">
          <Link to="/" className="inline-flex items-center gap-2">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-600 text-white">
              <Sparkles className="h-4 w-4" aria-hidden="true" />
            </div>
            <span className="text-xl font-semibold text-slate-900">Planova</span>
          </Link>
          <h1 className="mt-4 text-2xl font-bold tracking-tight text-slate-900">
            Create your Planova account
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Set your planning preferences to get started.
          </p>
        </div>

        <Card>
          <CardContent>
            <form onSubmit={handleSubmit} noValidate className="space-y-4">
              {formError && <Alert variant="error" message={formError} />}

              <Input
                label="Full name"
                name="full_name"
                type="text"
                autoComplete="name"
                placeholder="Alex Student"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                error={fieldErrors.full_name}
                required
              />

              <Input
                label="Email address"
                name="email"
                type="email"
                autoComplete="email"
                placeholder="you@example.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                error={fieldErrors.email}
                required
              />

              <Input
                label="Password"
                name="password"
                type="password"
                autoComplete="new-password"
                placeholder="At least 8 characters"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                error={fieldErrors.password}
                helperText="Use 8–72 characters."
                required
              />

              <div className="grid gap-4 sm:grid-cols-2">
                <Input
                  label="Timezone"
                  name="timezone"
                  type="text"
                  value={timezone}
                  onChange={(e) => setTimezone(e.target.value)}
                  helperText="IANA format (e.g. Asia/Kolkata)"
                />

                <Input
                  label="Daily max hours"
                  name="daily_hours"
                  type="number"
                  step="0.5"
                  min="0.5"
                  max="16"
                  value={dailyHours}
                  onChange={(e) => setDailyHours(e.target.value)}
                  error={fieldErrors.daily_hours}
                />
              </div>

              <Button type="submit" isLoading={isSubmitting} className="w-full">
                Create account
              </Button>
            </form>

            <p className="mt-5 text-center text-sm text-slate-600">
              Already have an account?{" "}
              <Link to="/login" className="font-medium text-indigo-600 hover:text-indigo-500">
                Sign in
              </Link>
            </p>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
