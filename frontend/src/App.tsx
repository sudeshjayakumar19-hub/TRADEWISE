import { AuthProvider } from "@/context/AuthContext";
import { ThemeProvider } from "@/context/ThemeContext";
import { WorkspaceProvider } from "@/context/WorkspaceContext";
import { AppRouter } from "@/routes/AppRouter";

export function App() {
  return (
    <ThemeProvider>
      <WorkspaceProvider>
        <AuthProvider>
          <AppRouter />
        </AuthProvider>
      </WorkspaceProvider>
    </ThemeProvider>
  );
}

export default App;
