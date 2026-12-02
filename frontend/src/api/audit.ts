import { apiRequest } from './client'

export interface AuditLogEntry {
  id: number
  occurred_at: string
  action: string
  entity_type: string | null
  entity_id: number | null
  tournament_id: number | null
  before_json: string | null
  after_json: string | null
  note: string | null
}

export interface AuditFilters {
  entityType?: string
  entityId?: number
  page?: number
}

export function listAudit(
  tournamentId: number,
  filters: AuditFilters = {},
): Promise<AuditLogEntry[]> {
  const query = new URLSearchParams()
  if (filters.entityType) query.set('entity_type', filters.entityType)
  if (filters.entityId !== undefined) query.set('entity_id', String(filters.entityId))
  if (filters.page !== undefined) query.set('page', String(filters.page))
  const params = query.toString()
  const suffix = params ? `?${params}` : ''
  return apiRequest(`/api/tournaments/${tournamentId}/audit${suffix}`)
}
