import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AppShell } from './layouts/AppShell';
import { ArchitecturePage } from './pages/ArchitecturePage';
import { ComponentExplorerPage } from './pages/ComponentExplorerPage';
import { InspectionHistoryPage } from './pages/InspectionHistoryPage';
import { InspectionWorkspacePage } from './pages/InspectionWorkspacePage';
import { NewInspectionPage } from './pages/NewInspectionPage';
import { OverviewPage } from './pages/OverviewPage';
import { ReportsPage } from './pages/ReportsPage';
import { SettingsPage } from './pages/SettingsPage';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 10_000,
      refetchOnWindowFocus: false,
    },
  },
});

export function AppRoutes() {
  return (
    <AppShell>
      <Routes>
        <Route path="/" element={<OverviewPage />} />
        <Route path="/new" element={<NewInspectionPage />} />
        <Route path="/inspections/:id" element={<InspectionWorkspacePage />} />
        <Route path="/explorer" element={<ComponentExplorerPage />} />
        <Route path="/history" element={<InspectionHistoryPage />} />
        <Route path="/reports" element={<ReportsPage />} />
        <Route path="/architecture" element={<ArchitecturePage />} />
        <Route path="/settings" element={<SettingsPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </AppShell>
  );
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <AppRoutes />
      </BrowserRouter>
    </QueryClientProvider>
  );
}
