export type ClaimStatus =
  "waiting" | "in_progress" | "waiting_for_signoff" | "decided";

export interface ClaimSummary {
  claim_id: string;
  customer_name: string;
  claim_type: string;
  amount_claimed: number;
  status: ClaimStatus;
}

export interface ClaimItem {
  description: string;
  category: string;
  amount: number;
}

export interface ClaimDocument {
  name: string;
  type: string;
  content: string;
}

export interface Decision {
  decision: string;
  payout: number;
  reason: string;
  policy_section: string;
}

export interface Payment {
  amount: number;
  signed_off_by: string | null;
}

export interface Claim extends ClaimSummary {
  policy_id: string;
  customer_id: string;
  submitted_on: string;
  incident_date: string;
  incident_location: string;
  summary: string;
  story: string;
  items: ClaimItem[];
  documents: ClaimDocument[];
  decision: Decision | null;
  payment: Payment | null;
}

export interface Trip {
  destination: string;
  departs_on: string;
  returns_on: string;
  trip_cost: number;
}

export interface Policy {
  policy_id: string;
  customer_id: string;
  customer_name: string;
  plan: string;
  add_ons: string[];
  purchased_on: string;
  sold_through: string;
  trip: Trip;
  travelers: string[];
  status: string;
}

export interface Step {
  id: number;
  kind: string;
  content: string;
}

export interface Handler {
  handler_id: string;
  name: string;
  role: string;
  can_approve_over_limit: boolean;
}

async function get<T>(path: string): Promise<T> {
  const response = await fetch(path);
  if (!response.ok)
    throw new Error(`GET ${path} failed: ${String(response.status)}`);
  return (await response.json()) as T;
}

async function post<T>(path: string, body: unknown): Promise<T> {
  const response = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!response.ok)
    throw new Error(`POST ${path} failed: ${String(response.status)}`);
  return (await response.json()) as T;
}

export const api = {
  listClaims: () => get<ClaimSummary[]>("/api/claims"),
  getClaim: (claimId: string) => get<Claim>(`/api/claims/${claimId}`),
  getPolicy: (policyId: string) => get<Policy>(`/api/policies/${policyId}`),
  getInstructions: () => get<{ instructions: string }>("/api/instructions"),
  listSteps: (claimId: string) => get<Step[]>(`/api/claims/${claimId}/steps`),
  listHandlers: () => get<Handler[]>("/api/handlers"),
  signOff: (claimId: string, handlerId: string) =>
    post<Claim>(`/api/claims/${claimId}/sign-off`, { handler_id: handlerId }),
};
