import { apiRequest } from './client'

export type WaitingReason =
  | 'assigned'
  | 'court_busy'
  | 'player_busy'
  | 'player_resting'

export type CourtState =
  | 'unavailable'
  | 'available'
  | 'changeover'
  | 'assigned'
  | 'in_progress'

export interface ScheduledMatch {
  id: number
  division_id: number
  stage: string
  round_number: number
  position: number
  entry_a_name: string | null
  entry_b_name: string | null
  status: string
  court_id: number | null
  started_at: string | null
  completed_at: string | null
}

export interface ScheduleQueueItem {
  match: ScheduledMatch
  division_name: string
  division_priority: number
  waiting_reason: WaitingReason | null
  blocked_player_name: string | null
  available_at: string | null
  can_assign: boolean
}

export interface ScheduleQueue {
  tournament_id: number
  items: ScheduleQueueItem[]
}

export interface CourtStatus {
  id: number
  tournament_id: number
  name: string
  sort_order: number
  is_available: boolean
  state: CourtState
  match: ScheduledMatch | null
  available_at: string | null
}

export interface ScheduleEstimate {
  tournament_id: number
  remaining_matches: number
  available_courts: number
  estimated_finish_at: string | null
  closing_time: string | null
  exceeds_closing_time: boolean
}

export function getScheduleQueue(tournamentId: number): Promise<ScheduleQueue> {
  return apiRequest(`/api/tournaments/${tournamentId}/queue`)
}

export function getCourtStatus(tournamentId: number): Promise<CourtStatus[]> {
  return apiRequest(`/api/tournaments/${tournamentId}/courts/status`)
}

export function getScheduleEstimate(tournamentId: number): Promise<ScheduleEstimate> {
  return apiRequest(`/api/tournaments/${tournamentId}/schedule/estimate`)
}

export function assignNextMatch(
  tournamentId: number,
  courtId?: number,
): Promise<ScheduledMatch> {
  return apiRequest(`/api/tournaments/${tournamentId}/queue/assign`, {
    method: 'POST',
    body: JSON.stringify(courtId === undefined ? {} : { court_id: courtId }),
    contentType: 'application/json',
  })
}

export function assignMatchToCourt(
  matchId: number,
  courtId: number,
): Promise<ScheduledMatch> {
  return apiRequest(`/api/matches/${matchId}/court`, {
    method: 'PUT',
    body: JSON.stringify({ court_id: courtId }),
    contentType: 'application/json',
  })
}

export function startMatch(matchId: number, courtId: number): Promise<ScheduledMatch> {
  return apiRequest(`/api/matches/${matchId}/start`, {
    method: 'POST',
    body: JSON.stringify({ court_id: courtId }),
    contentType: 'application/json',
  })
}

export function setCourtAvailability(
  courtId: number,
  isAvailable: boolean,
): Promise<{ id: number; is_available: boolean }> {
  return apiRequest(`/api/courts/${courtId}`, {
    method: 'PATCH',
    body: JSON.stringify({ is_available: isAvailable }),
    contentType: 'application/json',
  })
}
