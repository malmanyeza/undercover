import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { App } from "./App";
import { claim, fetchRoutes, policy } from "./test-fixtures";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  window.location.hash = "";
});

it("routes #/claims/CLM-1001 to the claim page", async () => {
  window.location.hash = "#/claims/CLM-1001";
  fetchRoutes({
    "/api/claims/CLM-1001": claim,
    "/api/policies/POL-2001": policy,
  });
  render(<App />);
  expect(
    await screen.findByText(/canceled because of a crew problem/),
  ).toBeDefined();
  expect(screen.getByText("Claims queue")).toBeDefined();
});

it("routes anything else to the queue page", async () => {
  fetchRoutes({ "/api/claims": [] });
  render(<App />);
  expect(await screen.findByText("Claims queue")).toBeDefined();
});
