// Automatic tests of the front end (run with: npm test).
// They check the level colours, the level names in English and Arabic, and the month format.
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import i18n from "./i18n";
import LevelBadge from "./components/LevelBadge";
import { formatMonth, levelColor } from "./levels";

describe("level display", () => {
  it("uses the spec colours", () => {
    expect(levelColor("watch")).toBe("#C8811A");
    expect(levelColor("stress")).toBe("#A8432F");
  });
  it("shows the level name, in English and Arabic", async () => {
    await i18n.changeLanguage("en");
    const { unmount } = render(<LevelBadge level="stress" />);
    expect(screen.getByTestId("level-badge")).toHaveTextContent("Stress");
    unmount();
    await i18n.changeLanguage("ar");
    render(<LevelBadge level="stress" />);
    expect(screen.getByTestId("level-badge")).toHaveTextContent("إجهاد");
    expect(document.documentElement.dir).toBe("rtl");
  });
  it("formats months", () => {
    expect(formatMonth("2026-10", "en")).toMatch(/Oct/);
  });
});
