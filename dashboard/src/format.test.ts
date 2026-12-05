import { expect, it } from "vitest";
import { claimTypeLabel, money } from "./format";

it("formats money as US dollars", () => {
  expect(money(1250)).toBe("$1,250.00");
  expect(money(420)).toBe("$420.00");
  expect(money(0.5)).toBe("$0.50");
  expect(money(0)).toBe("$0.00");
});

it("labels the claim types", () => {
  expect(claimTypeLabel("trip_delay")).toBe("Trip delay");
  expect(claimTypeLabel("trip_cancellation")).toBe("Trip cancellation");
  expect(claimTypeLabel("mystery")).toBe("mystery");
});
