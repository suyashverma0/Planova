import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";

import { AuthProvider } from "@/features/auth/AuthContext";
import { ProtectedRoute } from "@/features/auth/ProtectedRoute";
import { PublicOnlyRoute } from "@/features/auth/PublicOnlyRoute";
import { AiPlannerPage } from "@/pages/AiPlannerPage";
import { AnalyticsPage } from "@/pages/AnalyticsPage";
import { CreateGoalPage } from "@/pages/CreateGoalPage";
import { DashboardPage } from "@/pages/DashboardPage";
import { GoalDetailsPage } from "@/pages/GoalDetailsPage";
import { GoalsPage } from "@/pages/GoalsPage";
import { LandingPage } from "@/pages/LandingPage";
import { LoginPage } from "@/pages/LoginPage";
import { RegisterPage } from "@/pages/RegisterPage";
import { SchedulePage } from "@/pages/SchedulePage";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/" element={<LandingPage />} />

            <Route element={<PublicOnlyRoute />}>
              <Route path="/login" element={<LoginPage />} />
              <Route path="/register" element={<RegisterPage />} />
            </Route>

            <Route element={<ProtectedRoute />}>
              <Route path="/dashboard" element={<DashboardPage />} />
              <Route path="/goals" element={<GoalsPage />} />
              <Route path="/goals/new" element={<CreateGoalPage />} />
              <Route path="/goals/:goalId" element={<GoalDetailsPage />} />
              <Route path="/schedule" element={<SchedulePage />} />
              <Route path="/analytics" element={<AnalyticsPage />} />
              <Route path="/ai-planner" element={<AiPlannerPage />} />
            </Route>

            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </QueryClientProvider>
  );
}

export default App;
