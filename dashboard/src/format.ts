import type { ClaimStatus } from "./api";

export function money(amount: number): string {
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
  }).format(amount);
}

export const STATUS_LABELS: Record<ClaimStatus, string> = {
  waiting: "Waiting",
  in_progress: "In progress",
  waiting_for_signoff: "Waiting for sign-off",
  decided: "Decided",
};

export const CLAIM_TYPE_LABELS: Record<string, string> = {
  baggage: "Baggage",
  baggage_delay: "Baggage delay",
  emergency_medical: "Emergency medical",
  passport: "Passport",
  trip_cancellation: "Trip cancellation",
  trip_delay: "Trip delay",
  trip_interruption: "Trip interruption",
};

export function claimTypeLabel(claimType: string): string {
  return CLAIM_TYPE_LABELS[claimType] ?? claimType;
}

export function decisionLabel(decision: string): string {
  const labels: Record<string, string> = {
    approve: "Approved",
    decline: "Declined",
    refer: "Referred",
  };
  return labels[decision] ?? decision;
}
