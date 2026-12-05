import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { QueuePage } from "./pages";
import { fetchRoutes, summaries } from "./test-fixtures";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("shows a count for each state", async () => {
  fetchRoutes({ "/api/claims": summaries });
  render(<QueuePage />);
  const counts = await screen.findByLabelText("Claims by state");
  expect(await within(counts).findByText("Waiting")).toBeDefined();
  expect(within(counts).findByText("In progress")).toBeDefined();
  expect(within(counts).findByText("Waiting for sign-off")).toBeDefined();
  expect(within(counts).findByText("Decided")).toBeDefined();
  expect(counts.textContent).toContain("1");
});

it("lists every claim with its money and state", async () => {
  fetchRoutes({ "/api/claims": summaries });
  render(<QueuePage />);
  const table = await screen.findByRole("table");
  const rows = within(table).getAllByRole("row");
  expect(rows).toHaveLength(summaries.length + 1);
  const first = within(rows[1]).getAllByRole("cell");
  expect(within(first[0]).getByRole("link").getAttribute("href")).toBe(
    "#/claims/CLM-1001",
  );
  expect(first[1].textContent).toBe("Maya Patel");
  expect(first[2].textContent).toBe("Trip delay");
  expect(first[3].textContent).toBe("$420.00");
  expect(first[4].textContent).toBe("Waiting");
  expect(table.textContent).toContain("$1,250.00");
  expect(table.textContent).toContain("Waiting for sign-off");
});

it("says when the queue is unavailable", async () => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("offline")));
  render(<QueuePage />);
  expect(await screen.findByText(/unavailable/)).toBeDefined();
});
