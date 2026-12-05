import { useEffect, useState } from "react";
import {
  api,
  type Claim,
  type ClaimSummary,
  type Policy,
  type ClaimStatus,
} from "./api";
import { STATUS_LABELS, claimTypeLabel, decisionLabel, money } from "./format";

export function StatusBadge({ status }: Readonly<{ status: ClaimStatus }>) {
  return <span className={`badge ${status}`}>{STATUS_LABELS[status]}</span>;
}

export function QueuePage() {
  const [claims, setClaims] = useState<ClaimSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .listClaims()
      .then(setClaims)
      .catch((cause: unknown) => {
        setError(String(cause));
      });
  }, []);

  if (error)
    return <main className="page">The queue is unavailable: {error}</main>;
  if (!claims) return <main className="page">Loading the queue…</main>;

  const counts = (
    ["waiting", "in_progress", "waiting_for_signoff", "decided"] as const
  ).map((status) => ({
    status,
    count: claims.filter((claim) => claim.status === status).length,
  }));

  return (
    <main className="page">
      <h1>Claims queue</h1>
      <ul className="counts" aria-label="Claims by state">
        {counts.map(({ status, count }) => (
          <li key={status}>
            <StatusBadge status={status} />
            <span className="count">{count}</span>
          </li>
        ))}
      </ul>
      <section className="panel">
        <table>
          <thead>
            <tr>
              <th>Claim</th>
              <th>Customer</th>
              <th>Type</th>
              <th className="number">Amount claimed</th>
              <th>State</th>
            </tr>
          </thead>
          <tbody>
            {claims.map((claim) => (
              <tr key={claim.claim_id}>
                <td>
                  <a href={`#/claims/${claim.claim_id}`}>{claim.claim_id}</a>
                </td>
                <td>{claim.customer_name}</td>
                <td>{claimTypeLabel(claim.claim_type)}</td>
                <td className="number">{money(claim.amount_claimed)}</td>
                <td>
                  <StatusBadge status={claim.status} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </main>
  );
}

function paymentText(claim: Claim): string {
  if (claim.payment) {
    const paid = `Paid ${money(claim.payment.amount)}`;
    if (claim.payment.signed_off_by) {
      return `${paid} — signed off by ${claim.payment.signed_off_by}`;
    }
    return paid;
  }
  if (claim.status === "waiting_for_signoff") {
    return `Awaiting a handler's sign-off on ${money(claim.decision?.payout ?? 0)}`;
  }
  return "Not paid yet";
}

export function ClaimPage({ claimId }: Readonly<{ claimId: string }>) {
  const [claim, setClaim] = useState<Claim | null>(null);
  const [policy, setPolicy] = useState<Policy | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let current = true;
    api
      .getClaim(claimId)
      .then((loaded) => {
        if (!current) return;
        setClaim(loaded);
        api
          .getPolicy(loaded.policy_id)
          .then((loadedPolicy) => {
            if (current) setPolicy(loadedPolicy);
          })
          .catch((cause: unknown) => {
            if (current) setError(String(cause));
          });
      })
      .catch((cause: unknown) => {
        if (current) setError(String(cause));
      });
    return () => {
      current = false;
    };
  }, [claimId]);

  if (error)
    return <main className="page">This claim is unavailable: {error}</main>;
  if (!claim) return <main className="page">Loading {claimId}…</main>;

  const itemsTotal = claim.items.reduce((sum, item) => sum + item.amount, 0);

  return (
    <main className="page">
      <p className="crumb">
        <a href="#/">Claims queue</a> / {claim.claim_id}
      </p>
      <h1>
        {claim.claim_id} <span className="muted">— {claim.customer_name}</span>
      </h1>
      <p className="claim-meta">
        <StatusBadge status={claim.status} />
        <span>{claimTypeLabel(claim.claim_type)}</span>
        <span className="number">{money(claim.amount_claimed)} claimed</span>
      </p>

      <section className="panel">
        <h2>The customer's story</h2>
        <p className="summary">{claim.summary}</p>
        <p>{claim.story}</p>
        <p className="muted">
          Incident on {claim.incident_date} in {claim.incident_location};
          submitted on {claim.submitted_on}
        </p>
      </section>

      <section className="panel">
        <h2>Items claimed</h2>
        <table aria-label="Items claimed">
          <thead>
            <tr>
              <th>Item</th>
              <th>Category</th>
              <th className="number">Amount</th>
            </tr>
          </thead>
          <tbody>
            {claim.items.map((item) => (
              <tr key={item.description}>
                <td>{item.description}</td>
                <td>{item.category}</td>
                <td className="number">{money(item.amount)}</td>
              </tr>
            ))}
            <tr className="total">
              <td>Total claimed</td>
              <td />
              <td className="number">{money(itemsTotal)}</td>
            </tr>
          </tbody>
        </table>
      </section>

      <section className="panel">
        <h2>Documents</h2>
        {claim.documents.map((document) => (
          <details key={document.name}>
            <summary>
              {document.name} <span className="muted">({document.type})</span>
            </summary>
            <pre>{document.content}</pre>
          </details>
        ))}
      </section>

      {policy && (
        <section className="panel">
          <h2>Policy</h2>
          <dl className="policy">
            <dt>Policy</dt>
            <dd className="number">{policy.policy_id}</dd>
            <dt>Plan</dt>
            <dd>{policy.plan}</dd>
            <dt>Destination</dt>
            <dd>{policy.trip.destination}</dd>
            <dt>Trip dates</dt>
            <dd>
              {policy.trip.departs_on} to {policy.trip.returns_on}
            </dd>
            <dt>Trip cost</dt>
            <dd className="number">{money(policy.trip.trip_cost)}</dd>
            {policy.add_ons.length > 0 && (
              <>
                <dt>Add-ons</dt>
                <dd>{policy.add_ons.join(", ")}</dd>
              </>
            )}
          </dl>
        </section>
      )}

      <section className="panel decision" aria-label="Decision">
        <h2>Decision</h2>
        {claim.decision ? (
          <>
            <p className="decision-line">
              <span className={`decision-tag ${claim.decision.decision}`}>
                {decisionLabel(claim.decision.decision)}
              </span>
              {claim.decision.payout > 0 && (
                <span className="payout number">
                  {money(claim.decision.payout)}
                </span>
              )}
            </p>
            <p>{claim.decision.reason}</p>
            <p className="muted">
              Policy section: {claim.decision.policy_section}
            </p>
            <p className="payment">{paymentText(claim)}</p>
          </>
        ) : (
          <p className="muted">No decision yet.</p>
        )}
      </section>
    </main>
  );
}
