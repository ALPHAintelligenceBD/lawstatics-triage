export type CallRecord = {
  id: string;
  tenant_id: string;
  caller_phone: string;
  called_number: string;
  status: string;
  created_at: string;
  updated_at: string;
  state: Record<string, unknown>;
};

export type Packet = {
  id: string;
  call_id: string;
  summary: string;
  fact_table: Record<string, unknown>;
  risk_flags: string[];
  completeness_note: string;
  recommended_next_step: string;
};

export type TenantConfig = {
  tenant_id: string;
  display_name: string;
  provider_preference: string;
  intro_disclosure: string;
  recording_disclosure: string;
  escalation_keywords: string[];
  severe_injury_keywords: string[];
  question_policy: Record<string, { label: string; importance: number; enabled: boolean }>;
};
