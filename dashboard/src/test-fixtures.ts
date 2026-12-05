import { vi } from "vitest";
import type { Claim, ClaimSummary, Handler, Policy, Step } from "./api";

export function fetchRoutes(routes: Record<string, unknown>): void {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockImplementation((input: RequestInfo | URL) => {
      let url: string;
      if (typeof input === "string") url = input;
      else if (input instanceof URL) url = input.href;
      else url = input.url;
      const body = routes[url];
      if (body === undefined) {
        return Promise.resolve(new Response("{}", { status: 404 }));
      }
      return Promise.resolve(
        new Response(JSON.stringify(body), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }),
      );
    }),
  );
}

export const waiting: ClaimSummary = {
  claim_id: "CLM-1001",
  customer_name: "Maya Patel",
  claim_type: "trip_delay",
  amount_claimed: 420.0,
  status: "waiting",
};

export const summaries: ClaimSummary[] = [
  waiting,
  {
    ...waiting,
    claim_id: "CLM-1002",
    customer_name: "Tom Becker",
    claim_type: "baggage",
    amount_claimed: 1250.0,
    status: "in_progress",
  },
  {
    ...waiting,
    claim_id: "CLM-1003",
    customer_name: "Ana Silva",
    claim_type: "trip_cancellation",
    amount_claimed: 3100.0,
    status: "waiting_for_signoff",
  },
  {
    ...waiting,
    claim_id: "CLM-1004",
    customer_name: "Ivan Petrov",
    claim_type: "passport",
    amount_claimed: 250.0,
    status: "decided",
  },
];

export const policy: Policy = {
  policy_id: "POL-2001",
  customer_id: "CUS-3001",
  customer_name: "Maya Patel",
  plan: "premium",
  add_ons: [],
  purchased_on: "2026-04-22",
  sold_through: "Meridian Air checkout",
  trip: {
    destination: "Rome, Italy",
    departs_on: "2026-06-10",
    returns_on: "2026-06-18",
    trip_cost: 3100.0,
  },
  travelers: ["Maya Patel"],
  status: "active",
};

export const claim: Claim = {
  ...waiting,
  policy_id: "POL-2001",
  customer_id: "CUS-3001",
  submitted_on: "2026-06-24",
  incident_date: "2026-06-18",
  incident_location: "Rome, Italy",
  summary: "Flight home canceled by the airline",
  story: "My flight home from Rome was canceled because of a crew problem.",
  items: [
    {
      description: "Airport hotel, one night",
      category: "accommodation",
      amount: 245.0,
    },
    { description: "Dinner and breakfast", category: "meals", amount: 95.0 },
    { description: "Taxis", category: "transport", amount: 80.0 },
  ],
  documents: [
    {
      name: "Meridian Air cancellation notice",
      type: "carrier_report",
      content: "Flight MA 611 was canceled because of crew availability.",
    },
  ],
  decision: null,
  payment: null,
};

export const steps: Step[] = [
  { id: 1, kind: "tool", content: 'get_claim -> {"claim_id":"CLM-1002"}' },
  { id: 2, kind: "model", content: "Reading the policy wording." },
  {
    id: 3,
    kind: "tool",
    content: 'record_decision(approve, $420.00) -> {"status":"in_progress"}',
  },
];

export const handlers: Handler[] = [
  {
    handler_id: "HND-01",
    name: "Dana Whitfield",
    role: "Senior Claims Handler",
    can_approve_over_limit: true,
  },
  {
    handler_id: "HND-02",
    name: "Marcus Oyelaran",
    role: "Claims Handler",
    can_approve_over_limit: true,
  },
];
