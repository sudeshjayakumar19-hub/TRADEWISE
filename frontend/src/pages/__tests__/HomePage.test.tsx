import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";
import { AuthProvider } from "@/context/AuthContext";
import { ThemeProvider } from "@/context/ThemeContext";
import { AppRoutes } from "@/routes/AppRouter";

describe("TRADEWISE Milestone 1 Shell & Navigation", () => {
  it("renders the landing placeholder and displays backend health when online", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = typeof input === "string" ? input : input.toString();
      if (url.endsWith("/users/me")) {
        return Promise.resolve(
          new Response(JSON.stringify({ detail: "Authentication required." }), {
            status: 401,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }
      return Promise.resolve(
        new Response(
          JSON.stringify({
            status: "ok",
            service: "TRADEWISE API",
            version: "0.1.0",
            environment: "development",
            database_dialect: "sqlite",
            markets_supported: ["IN", "US"],
            timestamp: "2026-12-24T16:30:00Z",
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        ),
      );
    });

    render(
      <ThemeProvider>
        <AuthProvider>
          <MemoryRouter initialEntries={["/"]}>
            <AppRoutes />
          </MemoryRouter>
        </AuthProvider>
      </ThemeProvider>,
    );

    expect(
      screen.getByRole("heading", { name: /learn & practice equity markets/i }),
    ).toBeInTheDocument();
    expect(screen.getByText(/India Market/i)).toBeInTheDocument();
    expect(screen.getByText(/United States Market/i)).toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getByText(/TRADEWISE API/i)).toBeInTheDocument();
    });

    fetchSpy.mockRestore();
  });

  it("navigates to placeholder routes cleanly", async () => {
    const user = userEvent.setup();
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockRejectedValue(new Error("offline"));

    render(
      <ThemeProvider>
        <AuthProvider>
          <MemoryRouter initialEntries={["/"]}>
            <AppRoutes />
          </MemoryRouter>
        </AuthProvider>
      </ThemeProvider>,
    );

    await user.click(screen.getByRole("link", { name: "Markets" }));
    expect(
      await screen.findByRole("heading", { name: /India Market Dashboard/i }),
    ).toBeInTheDocument();

    fetchSpy.mockRestore();
  });
});
