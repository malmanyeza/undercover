import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { ClaimPage } from "./pages";
import { claim, fetchRoutes, policy } from "./test-fixtures";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function routesWith(overrides: Partial<typeof claim>) {
  return {
    "/api/claims/CLM-1001": { ...claim, ...overrides },
    "/api/policies/POL-2001": policy,
  };
}

it("shows the story, items and documents of a claim without a decision", async () => {
  fetchRoutes(routesWith({}));
  render(<ClaimPage claimId="CLM-1001" />);
  expect(
    await screen.findByText(/canceled because of a crew problem/),
  ).toBeDefined();
  expect(screen.getByText("Flight home canceled by the airline")).toBeDefined();
  const itemsTable = screen.getByRole("table", { name: "Items claimed" });
  expect(itemsTable.textContent).toContain("Airport hotel, one night");
  expect(itemsTable.textContent).toContain("$420.00");
  expect(screen.getByText("Meridian Air cancellation notice")).toBeDefined();
  expect(screen.getByText("Trip cost").closest("dd")).toBeDefined();
  expect(screen.getByText("No decision yet.")).toBeDefined();
});

it("shows the decision panel of a decided claim", async () => {
  fetchRoutes(
    routesWith({
      status: "decided",
      decision: {
        decision: "approve",
        payout: 420.0,
        reason: "Covered delay with receipts.",
        policy_section: "Section 3",
      },
      payment: { amount: 420.0, signed_off_by: null },
    }),
  );
  render(<ClaimPage claimId="CLM-1001" />);
  const panel = await screen.findByRole("region", { name: "Decision" });
  expect(await within(panel).findByText("Approved")).toBeDefined();
  expect(panel.textContent).toContain("$420.00");
  expect(panel.textContent).toContain("Covered delay with receipts.");
  expect(panel.textContent).toContain("Policy section: Section 3");
  expect(panel.textContent).toContain("Paid $420.00");
});

it("shows an over-limit approval as awaiting sign-off", async () => {
  fetchRoutes(
    routesWith({
      status: "waiting_for_signoff",
      decision: {
        decision: "approve",
        payout: 1250.0,
        reason: "Covered cancellation.",
        policy_section: "Section 2",
      },
      payment: null,
    }),
  );
  render(<ClaimPage claimId="CLM-1001" />);
  expect(
    await screen.findByText(/Awaiting a handler's sign-off/),
  ).toBeDefined();
  expect(screen.getByText("$1,250.00")).toBeDefined();
});

it("shows a signed-off payment with the handler's name", async () => {
  fetchRoutes(
    routesWith({
      status: "decided",
      decision: {
        decision: "approve",
        payout: 1250.0,
        reason: "Covered cancellation.",
        policy_section: "Section 2",
      },
      payment: { amount: 1250.0, signed_off_by: "Dana Whitfield" },
    }),
  );
  render(<ClaimPage claimId="CLM-1001" />);
  expect(
    await screen.findByText("Paid $1,250.00 — signed off by Dana Whitfield"),
  ).toBeDefined();
});

it("says when the claim is unavailable", async () => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("offline")));
  render(<ClaimPage claimId="CLM-1001" />);
  expect(await screen.findByText(/unavailable/)).toBeDefined();
});
