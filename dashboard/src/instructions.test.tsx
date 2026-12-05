import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { InstructionsPage } from "./pages";
import { fetchRoutes } from "./test-fixtures";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const INSTRUCTIONS =
  "# UnderCover Agent instructions\n\nYou work claims for UnderCover Travel Insurance.";

it("renders the agent's instructions read only", async () => {
  fetchRoutes({ "/api/instructions": { instructions: INSTRUCTIONS } });
  render(<InstructionsPage />);
  expect(
    await screen.findByText(/You work claims for UnderCover/),
  ).toBeDefined();
  expect(document.querySelector("input")).toBeNull();
  expect(document.querySelector("textarea")).toBeNull();
  expect(document.querySelector("button")).toBeNull();
});

it("says when the instructions are unavailable", async () => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("offline")));
  render(<InstructionsPage />);
  expect(await screen.findByText(/unavailable/)).toBeDefined();
});
