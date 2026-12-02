import "@/App.css";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { Show } from "@clerk/react";
import ClerkAuthProvider from "@/components/auth/ClerkAuthProvider";
import { ThemeProvider, useTheme } from "@/context/ThemeContext";
import { WorkspaceProvider } from "@/context/WorkspaceContext";
import { Toaster } from "@/components/ui/sonner";
import { TooltipProvider } from "@/components/ui/tooltip";
import { SignInPage, OwnerSetupPage } from "@/features/auth/AuthPages";
import AccessGate from "@/features/auth/AccessGate";
import AppShell from "@/app/AppShell";

function ProtectedWorkspace() {
  return (
    <>
      <Show when="signed-in">
        <WorkspaceProvider>
          <AccessGate>
            <AppShell />
          </AccessGate>
        </WorkspaceProvider>
      </Show>
      <Show when="signed-out"><Navigate to="/sign-in" replace /></Show>
    </>
  );
}

function ThemedToaster() {
  const { theme } = useTheme();
  return <Toaster theme={theme} position="bottom-right" />;
}

function App() {
  return (
    <ThemeProvider>
      <TooltipProvider delayDuration={200}>
        <BrowserRouter>
          <ClerkAuthProvider>
            <Routes>
              <Route path="/sign-in/*" element={<SignInPage />} />
              <Route path="/sign-up/*" element={<OwnerSetupPage />} />
              <Route path="/*" element={<ProtectedWorkspace />} />
            </Routes>
          </ClerkAuthProvider>
          <ThemedToaster />
        </BrowserRouter>
      </TooltipProvider>
    </ThemeProvider>
  );
}

export default App;
