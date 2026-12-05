import { cleanup } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { api } from "./api";
import { claim, fetchRoutes, policy } from "./test-fixtures";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("gets a claim and its policy", async () => {
  fetchRoutes({
    "/api/claims/CLM-1001": claim,
    "/api/policies/POL-2001": policy,
  });
  await expect(api.getClaim("CLM-1001")).resolves.toMatchObject({
    claim_id: "CLM-1001",
    customer_name: "Maya Patel",
  });
  await expect(api.getPolicy("POL-2001")).resolves.toMatchObject({
    plan: "premium",
    trip: { trip_cost: 3100.0 },
  });
});

it("throws when a route fails", async () => {
  fetchRoutes({});
  await expect(api.getClaim("CLM-9999")).rejects.toThrow("404");
});
