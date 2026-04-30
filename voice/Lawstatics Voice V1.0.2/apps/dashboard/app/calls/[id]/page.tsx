import { getCall, getPacket } from "@/lib/api";

export default async function CallDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const call = await getCall(id).catch(() => null);
  const packet = await getPacket(id).catch(() => null);

  return (
    <div className="grid cols-2">
      <article className="card">
        <h2>Call State</h2>
        <pre className="code">{JSON.stringify(call, null, 2)}</pre>
      </article>
      <article className="card">
        <h2>Decision Packet</h2>
        <pre className="code">{JSON.stringify(packet, null, 2)}</pre>
      </article>
    </div>
  );
}
