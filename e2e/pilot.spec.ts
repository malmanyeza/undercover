import { expect, test } from "@playwright/test";

test.beforeEach(async ({ request }) => {
  const response = await request.post("/api/seed");
  await expect(response).toBeOK();
});

test("the queue lists 25 claims with their state counts", async ({ page }) => {
  await page.goto("/");
  const rows = page.getByRole("table").getByRole("row");
  await expect(rows).toHaveCount(26);
  const first = rows.nth(1).getByRole("cell");
  await expect(first.nth(0)).toContainText("CLM-1001");
  await expect(first.nth(1)).toContainText("Maya Patel");
  await expect(first.nth(3)).toContainText("$420.00");
  await expect(first.nth(4)).toContainText("Waiting");
  await expect(page.getByLabel("Claims by state")).toContainText("25");
});

test("a claim page shows the story, items and documents", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: "CLM-1001" }).click();
  await expect(page.getByText(/My flight home from Rome/)).toBeVisible();
  const items = page.getByRole("table", { name: "Items claimed" });
  await expect(items).toContainText("Airport hotel, one night");
  await expect(items).toContainText("$420.00");
  await expect(
    page.getByText("Meridian Air cancellation notice"),
  ).toBeVisible();
  await expect(page.getByText("No decision yet.")).toBeVisible();
});

test("a decided claim shows its decision and payment", async ({
  page,
  request,
}) => {
  await request.post("/api/claims/CLM-1002/start");
  await request.post("/api/claims/CLM-1002/decision", {
    data: {
      decision: "approve",
      payout: 420.0,
      reason: "Covered delay with receipts.",
      policy_section: "Section 3",
    },
  });
  await request.post("/api/claims/CLM-1002/payment", {
    data: { amount: 420.0 },
  });
  await page.goto("/#/claims/CLM-1002");
  const panel = page.getByRole("region", { name: "Decision" });
  await expect(panel).toContainText("Approved");
  await expect(panel).toContainText("$420.00");
  await expect(panel).toContainText("Covered delay with receipts.");
  await expect(panel).toContainText("Policy section: Section 3");
  await expect(panel).toContainText("Paid $420.00");
  await page.goto("/");
  await expect(page.getByLabel("Claims by state")).toContainText("Decided");
});

test("a $1,250.00 payment is blocked until a handler signs off", async ({
  page,
  request,
}) => {
  await request.post("/api/claims/CLM-1003/start");
  await request.post("/api/claims/CLM-1003/decision", {
    data: {
      decision: "approve",
      payout: 1250.0,
      reason: "Covered cancellation.",
      policy_section: "Section 2",
    },
  });
  await page.goto("/#/claims/CLM-1003");
  await expect(
    page.getByText("Awaiting a handler's sign-off on $1,250.00"),
  ).toBeVisible();
  await expect(page.getByLabel("Handler")).toContainText("Dana Whitfield");
  await page.getByRole("button", { name: "Sign off" }).click();
  await expect(
    page.getByText("Paid $1,250.00 — signed off by Dana Whitfield"),
  ).toBeVisible();
  await expect(page.locator(".claim-meta .badge")).toContainText("Decided");
});

test("the instructions page shows the agent's instructions read only", async ({
  page,
  request,
}) => {
  const response = await request.get("/api/instructions");
  const { instructions } = (await response.json()) as { instructions: string };
  await page.goto("/#/instructions");
  await expect(
    page.getByRole("heading", { name: "Agent instructions" }),
  ).toBeVisible();
  await expect(page.locator(".instructions")).toHaveText(instructions);
  await expect(page.locator("input, textarea, button, select")).toHaveCount(0);
});
