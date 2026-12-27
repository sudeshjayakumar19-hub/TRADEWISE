import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { ThemeToggle } from "@/components/layout/ThemeToggle";
import { ThemeProvider } from "@/context/ThemeContext";

describe("ThemeToggle", () => {
  it("switches between dark and light themes and persists preference", async () => {
    const user = userEvent.setup();

    render(
      <ThemeProvider>
        <ThemeToggle />
      </ThemeProvider>,
    );

    const darkButton = screen.getByRole("button", { name: /switch to dark theme/i });
    const lightButton = screen.getByRole("button", { name: /switch to light theme/i });

    await user.click(darkButton);
    expect(document.documentElement.classList.contains("dark")).toBe(true);
    expect(window.localStorage.getItem("tradewise-theme")).toBe("dark");
    expect(darkButton).toHaveAttribute("aria-pressed", "true");

    await user.click(lightButton);
    expect(document.documentElement.classList.contains("dark")).toBe(false);
    expect(window.localStorage.getItem("tradewise-theme")).toBe("light");
    expect(lightButton).toHaveAttribute("aria-pressed", "true");
  });
});
