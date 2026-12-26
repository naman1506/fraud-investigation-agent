export type Row = {
  id: string
  transaction_id: string
  amount: number
  merchant: string
  category: string
  created: string
  fraud_probability: number | null
  risk_level: string | null
  status: string
  provider: string
}
export type Cases = { items: Row[]; total: number }
export type Activity = { date: string; cases: number; high: number; pending: number; fraud: number }
export type Metrics = {
  total: number
  pending: number
  high: number
  fraud: number
  risk: Record<string, number>
  activity: Activity[]
  statuses: Record<string, number>
}
export type Receipt = {
  transaction_id: string
  amount: number
  merchant_category: string
  timestamp: string
}
export type Report = {
  summary: string
  indicators: { kind: string; text: string; evidence_id: string }[]
  recommended_action: string
  confidence: string
  limitations: string[]
  missing_evidence: string[]
  policy_refs: string[]
  model_version: string
  investigated_at: string
}
export type Review = { reviewer: string; decision: string; notes: string }
export type Match = {
  id: string
  summary: string
  decision?: string
  similarity: number
  decided_at?: string
}
export type Detail = Row & {
  transaction: Record<string, string | number | boolean>
  prediction: null | { model_version: string; top_factors: { feature: string; impact: number }[] }
  evidence: {
    id: string
    tool: string
    ok: boolean
    duration_ms: number
    data: Record<string, unknown> & { matches?: Match[] }
  }[]
  report: Report | null
  review: Review | null
  trace: {
    event: string
    time: string
    previous?: string
    status?: string
    reviewer?: string
    id?: string
  }[]
  updated: string
  usage: Record<string, number | boolean> | null
}
export type Info = {
  provider: string
  model: string
  metadata: {
    version: string
    threshold: number
    depth: number
    validation_ap: number
    validation_brier: number
    splits: number[]
    importance: Record<string, number>
  }
  embedding: string
  max_tools: number
  environment: string
}
export type Scores = {
  precision: number
  recall: number
  f1: number
  fpr: number
  pr_auc: number
  tn: number
  fp: number
  fn: number
  tp: number
  mean_ms: number
  median_ms: number
}
export type Evaluation = {
  id: string
  created: string
  size: number
  data: {
    provider: string
    version: string
    full_holdout?: boolean
    cohort?: { positives: number }
    paired_f1?: { low: number; high: number; delta: number }
    systems: Record<string, Scores>
    quality: {
      cost: number | null
      calls: number
      failure: number
      validity: number | null
      completion: number
      tools: Record<string, number>
      tokens_in: number
      tokens_out: number
    }
  }
}
