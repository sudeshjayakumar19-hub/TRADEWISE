import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";
import { AuthProvider } from "@/context/AuthContext";
import { ThemeProvider } from "@/context/ThemeContext";
import { AppRoutes } from "@/routes/AppRouter";

const MOCK_USER = {
  id: "11111111-1111-1111-1111-111111111111",
  email: "trader@example.com",
  full_name: "Priya Nair",
  is_active: true,
  is_email_verified: false,
  email_verified_at: null,
  role: "user",
  created_at: "2026-12-24T16:00:00Z",
  updated_at: "2026-12-24T16:00:00Z",
  preferences: {
    id: "22222222-2222-2222-2222-222222222222",
    user_id: "11111111-1111-1111-1111-111111111111",
    theme: "light" as const,
    default_market: "IN" as const,
    default_currency: "INR" as const,
    updated_at: "2026-12-24T16:00:00Z",
  },
};

function renderApp(initialEntries: string[]) {
  return render(
    <ThemeProvider>
      <AuthProvider>
        <MemoryRouter initialEntries={initialEntries}>
          <AppRoutes />
        </MemoryRouter>
      </AuthProvider>
    </ThemeProvider>,
  );
}

describe("TRADEWISE Milestone 2 Authentication Flows", () => {
  it("redirects unauthenticated users from protected /settings route to /login", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ detail: "Authentication required." }), {
        status: 401,
        headers: { "Content-Type": "application/json" },
      }),
    );

    renderApp(["/settings"]);

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /sign in to tradewise/i })).toBeInTheDocument();
    });

    fetchSpy.mockRestore();
  });

  it("registers a user and navigates to email verification with honest delivery notice", async () => {
    const user = userEvent.setup();
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = typeof input === "string" ? input : input.toString();
      if (url.endsWith("/users/me")) {
        return Promise.resolve(
          new Response(JSON.stringify({ detail: "Authentication required." }), { status: 401 }),
        );
      }
      if (url.endsWith("/auth/register")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              user: MOCK_USER,
              message: "Account created. Please verify your email address.",
              email_sent: false,
              email_delivery_mode: "local_outbox",
              delivery_notice: "Captured in local dev outbox instead of being emailed.",
            }),
            { status: 201, headers: { "Content-Type": "application/json" } },
          ),
        );
      }
      return Promise.resolve(new Response("{}", { status: 200 }));
    });

    renderApp(["/register"]);

    await waitFor(() => {
      expect(screen.getByLabelText(/full name/i)).toBeInTheDocument();
    });

    await user.type(screen.getByLabelText(/full name/i), "Priya Nair");
    await user.type(screen.getByLabelText(/email address/i), "trader@example.com");
    await user.type(screen.getByLabelText(/^password$/i), "SecurePass123");
    await user.type(screen.getByLabelText(/confirm password/i), "SecurePass123");
    await user.click(screen.getByRole("button", { name: /create account/i }));

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /email verification/i })).toBeInTheDocument();
    });
    expect(screen.getByText(/captured in local dev outbox/i)).toBeInTheDocument();

    fetchSpy.mockRestore();
  });

  it("signs in, displays profile settings & sessions, and signs out cleanly", async () => {
    const user = userEvent.setup();
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = typeof input === "string" ? input : input.toString();
      if (url.endsWith("/users/me")) {
        return Promise.resolve(
          new Response(JSON.stringify({ detail: "Authentication required." }), { status: 401 }),
        );
      }
      if (url.endsWith("/auth/login")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({ user: MOCK_USER, message: "Signed in successfully." }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          ),
        );
      }
      if (url.endsWith("/auth/sessions")) {
        return Promise.resolve(
          new Response(
            JSON.stringify([
              {
                id: "sess-1",
                user_agent: "Vitest Browser",
                ip_address: "127.0.0.1",
                created_at: "2026-12-24T16:00:00Z",
                last_seen_at: "2026-12-24T16:05:00Z",
                expires_at: "2026-12-31T16:00:00Z",
                is_current: true,
              },
            ]),
            { status: 200, headers: { "Content-Type": "application/json" } },
          ),
        );
      }
      if (url.endsWith("/auth/logout")) {
        return Promise.resolve(
          new Response(JSON.stringify({ message: "Signed out successfully." }), { status: 200 }),
        );
      }
      return Promise.resolve(new Response("{}", { status: 200 }));
    });

    renderApp(["/login"]);

    await waitFor(() => {
      expect(screen.getByLabelText(/email address/i)).toBeInTheDocument();
    });

    await user.type(screen.getByLabelText(/email address/i), "trader@example.com");
    await user.type(screen.getByLabelText(/^password$/i), "SecurePass123");
    await user.click(screen.getByRole("button", { name: /^sign in$/i }));

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /profile & settings/i })).toBeInTheDocument();
    });
    expect(await screen.findByText(/Vitest Browser/i)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /^sign out$/i }));
    await waitFor(() => {
      expect(screen.getByRole("link", { name: /sign in/i })).toBeInTheDocument();
    });

    fetchSpy.mockRestore();
  });

  it("auto-verifies an email token from the query string", async () => {
    const verifiedUser = { ...MOCK_USER, is_email_verified: true };
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = typeof input === "string" ? input : input.toString();
      if (url.endsWith("/auth/verify-email")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({ user: verifiedUser, message: "Email address verified successfully." }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          ),
        );
      }
      if (url.endsWith("/users/me")) {
        return Promise.resolve(
          new Response(JSON.stringify(verifiedUser), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }
      return Promise.resolve(new Response("{}", { status: 200 }));
    });

    renderApp(["/verify-email?token=valid-sample-token-123456"]);

    await waitFor(() => {
      expect(screen.getByText(/email address verified successfully/i)).toBeInTheDocument();
    });

    fetchSpy.mockRestore();
  });

  it("submits forgot-password and reset-password workflows cleanly", async () => {
    const user = userEvent.setup();
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = typeof input === "string" ? input : input.toString();
      if (url.endsWith("/users/me")) {
        return Promise.resolve(new Response("{}", { status: 401 }));
      }
      if (url.endsWith("/auth/forgot-password")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              message: "Password reset request processed.",
              email_sent: false,
              email_delivery_mode: "local_outbox",
              delivery_notice: "Reset link captured in local dev outbox.",
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          ),
        );
      }
      if (url.endsWith("/auth/reset-password")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              message: "Password reset successfully. Please sign in with your new password.",
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          ),
        );
      }
      return Promise.resolve(new Response("{}", { status: 200 }));
    });

    renderApp(["/forgot-password"]);

    await user.type(screen.getByLabelText(/email address/i), "trader@example.com");
    await user.click(screen.getByRole("button", { name: /request password reset/i }));

    await waitFor(() => {
      expect(screen.getByText(/reset link captured in local dev outbox/i)).toBeInTheDocument();
    });

    await user.click(screen.getByRole("link", { name: /proceed to reset password/i }));
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /set a new password/i })).toBeInTheDocument();
    });

    await user.type(screen.getByLabelText(/reset token/i), "valid-reset-token-123456");
    await user.type(screen.getByLabelText(/^new password$/i), "ResetPassword123");
    await user.type(screen.getByLabelText(/confirm new password/i), "ResetPassword123");
    await user.click(screen.getByRole("button", { name: /reset password/i }));

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /sign in to tradewise/i })).toBeInTheDocument();
      expect(screen.getByText(/password reset successfully/i)).toBeInTheDocument();
    });

    fetchSpy.mockRestore();
  });
});
