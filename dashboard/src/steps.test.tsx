import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { StepsPanel } from "./pages";
import { fetchRoutes, steps } from "./test-fixtures";

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

it("shows the agent's steps in order", async () => {
  fetchRoutes({ "/api/claims/CLM-1002/steps": steps });
  render(<StepsPanel claimId="CLM-1002" status="in_progress" />);
  const list = await screen.findByLabelText("Steps");
  expect(list.textContent).toContain("get_claim");
  expect(list.textContent).toContain("Reading the policy wording.");
  expect(list.textContent).toContain("record_decision");
});

it("hides the panel until the agent has taken a step", () => {
  fetchRoutes({ "/api/claims/CLM-1002/steps": [] });
  render(<StepsPanel claimId="CLM-1002" status="in_progress" />);
  expect(screen.queryByLabelText("Steps")).toBeNull();
});

it("polls every two seconds while the claim is in progress", async () => {
  vi.useFakeTimers();
  const fetchSpy = vi
    .fn()
    .mockResolvedValue(new Response(JSON.stringify(steps), { status: 200 }));
  vi.stubGlobal("fetch", fetchSpy);
  render(<StepsPanel claimId="CLM-1002" status="in_progress" />);
  await vi.advanceTimersByTimeAsync(0);
  const afterLoad = fetchSpy.mock.calls.length;
  expect(afterLoad).toBeGreaterThan(0);
  await vi.advanceTimersByTimeAsync(6000);
  expect(fetchSpy.mock.calls).toHaveLength(afterLoad + 3);
});

it("stops polling once the claim leaves in progress", async () => {
  vi.useFakeTimers();
  const fetchSpy = vi
    .fn()
    .mockResolvedValue(new Response(JSON.stringify(steps), { status: 200 }));
  vi.stubGlobal("fetch", fetchSpy);
  const { rerender } = render(
    <StepsPanel claimId="CLM-1002" status="in_progress" />,
  );
  await vi.advanceTimersByTimeAsync(0);
  rerender(<StepsPanel claimId="CLM-1002" status="decided" />);
  await vi.advanceTimersByTimeAsync(0);
  const afterLeave = fetchSpy.mock.calls.length;
  await vi.advanceTimersByTimeAsync(6000);
  expect(fetchSpy.mock.calls).toHaveLength(afterLeave);
});
