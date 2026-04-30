import type { CallRecord, Packet, TenantConfig } from "@/lib/types";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

async function readJson<T>(path: string): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, { cache: "no-store" });
  if (!response.ok) {
    throw new Error(`Request failed for ${path}`);
  }
  return response.json() as Promise<T>;
}

export function listCalls(): Promise<CallRecord[]> {
  return readJson<CallRecord[]>("/v1/calls");
}

export function getCall(callId: string): Promise<CallRecord> {
  return readJson<CallRecord>(`/v1/calls/${callId}`);
}

export function getPacket(callId: string): Promise<Packet> {
  return readJson<Packet>(`/v1/calls/${callId}/packet`);
}

export function getConfig(tenantId: string): Promise<TenantConfig> {
  return readJson<TenantConfig>(`/v1/tenants/${tenantId}/config`);
}
