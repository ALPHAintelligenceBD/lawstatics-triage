import { getConfig } from "@/lib/api";

export default async function ConfigPage() {
  const config = await getConfig("tenant_demo").catch(() => null);

  return (
    <div className="grid cols-2">
      <article className="card">
        <h2>Tenant Configuration</h2>
        <p>
          This page is intentionally compact: one screen should show the provider choice, disclosure
          text, escalation keywords, and question policy together.
        </p>
        <pre className="code">{JSON.stringify(config, null, 2)}</pre>
      </article>
      <article className="card">
        <h2>Operator Notes</h2>
        <ul>
          <li>Provider preference determines whether OpenAI or Google is used for the live lane.</li>
          <li>Question policy determines which facts the assistant should keep chasing.</li>
          <li>Escalation keywords are deterministic triggers, not hidden model behavior.</li>
        </ul>
      </article>
    </div>
  );
}
