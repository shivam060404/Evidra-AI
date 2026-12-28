export type Field = {
  value: string | null;
  text: string | null;
  reason?: string;
  supersedes?: Field;
  page: number;
  actor: string;
  origin: string;
  confidence?: number | null;
};
export type Doc = {
  id: string;
  version?: number;
  retryable?: boolean;
  error?: string;
  supersedes?: string;
  format?: "pdf" | "jpg" | "png";
  status: string;
  fields?: Record<string, Field>;
  mode?: "live" | "replay";
  elapsed_ms?: number;
  usage?: { pages_processed?: number };
};
export type Action = {
  id: string;
  digest: string;
  status: string;
  payload: {
    kind: string;
    amount: string;
    expected: string;
    fault: string;
    key: string;
    version: number;
    snapshot: string;
  };
  decision?: { reason: string };
  manual_review?: boolean;
  recovery_pending?: boolean;
  verification?: {
    ok: boolean;
    total: string;
    operation: { id: string };
    entries: { amount: string; id: string }[];
  };
};
export type Summary = {
  id: string;
  version: number;
  status: string;
  owner: string;
  loan: string;
  variant: string;
};
export type Detail = Pick<Summary, "id" | "version" | "status"> & {
  data: {
    loan: string;
    owner: string;
    docs: Record<string, Doc>;
    document_history?: Record<string, Doc>;
    replacement_notice?: string;
    actions: Action[];
    available_actions?: string[];
    snapshot?: string;
    run: string;
    question?: string;
    question_id?: string;
    attachment_notice?: string;
    explanation?: Record<string, string>;
    busy?: string;
    failed_investigation?: string;
    error?: string;
    change?: string;
    closure?: { reason: string };
    review_note?: string;
    messages: { text: string; recorded?: boolean; attachment_id?: string }[];
    result?: {
      review: string | null;
      credit: string;
      principal: string;
      fee: string;
      premium: string;
      expected: string;
      deductions: string;
      residual: string;
      findings: string[];
      reason?: string;
    };
    rules?: {
      url: string;
      id: string;
      version: string;
      status: string;
      summary: string;
    }[];
    suggestion?: { hypotheses: string[] };
  };
};
export type Send = (
  route: string,
  payload?: Record<string, unknown>,
) => Promise<void>;
