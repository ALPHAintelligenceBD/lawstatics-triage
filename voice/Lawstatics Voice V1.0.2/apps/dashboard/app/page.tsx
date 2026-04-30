import Link from "next/link";
import { listCalls } from "@/lib/api";

export default async function HomePage() {
  const calls = await listCalls().catch(() => []);

  return (
    <div className="grid">
      <section className="grid cols-2">
        <article className="card kpi">
          <span className="badge">Calls</span>
          <strong>{calls.length}</strong>
          <span>Recorded call sessions in the current backend state.</span>
        </article>
        <article className="card">
          <h2>What this dashboard controls</h2>
          <p>
            Intake staff can review packets and transcripts. Firm admins can edit provider preference,
            question importance, recording disclosure, and escalation keywords.
          </p>
        </article>
      </section>

      <section className="card">
        <h2>Call Queue</h2>
        <div className="list">
          {calls.length === 0 ? (
            <p>No calls have been created yet. Use the backend and websocket flow to seed a call.</p>
          ) : (
            calls.map((call) => (
              <div className="list-row" key={call.id}>
                <div>
                  <strong>{call.id}</strong>
                  <div>{call.caller_phone}</div>
                </div>
                <div>
                  <div>{call.status}</div>
                  <Link className="button-link" href={`/calls/${call.id}`}>
                    Review
                  </Link>
                </div>
              </div>
            ))
          )}
        </div>
      </section>
    </div>
  );
}
