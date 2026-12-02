import { apiRequest } from './client'
import type { Player, SkillLevel } from './roster'

export interface Tournament {
  id: number
  name: string
  start_date: string | null
  end_date: string | null
  status: string
  is_active: boolean
  rest_minutes: number
  match_minutes: number
  changeover_minutes: number
  closing_time: string | null
  created_at: string
  updated_at: string
}

export interface Court {
  id?: number
  tournament_id?: number
  name: string
  sort_order?: number
  is_available: boolean
}

export interface Division {
  id: number
  tournament_id: number
  name: string
  gender_group: 'men' | 'women' | 'mixed'
  skill_level: string
  age_min: number | null
  age_max: number | null
  format: 'round_robin' | 'pools_knockout'
  status: string
  priority: number
  advance_per_pool: number
  third_place_match: boolean
  points_to_win: number
  win_by: number
  best_of: 1 | 3
  diff_cap: number | null
  forfeit_score_winner: number
  forfeit_score_loser: number
  created_at: string
  updated_at: string
}

export interface PairEntry {
  id: number
  division_id: number
  display_name: string
  paid: boolean
  status: string
  players: Array<Pick<Player, 'id' | 'first_name' | 'last_name' | 'nickname' | 'gender' | 'skill_level'>>
  created_at: string
  updated_at: string
}

export interface FormatSuggestion {
  entry_count: number
  can_run: boolean
  format: 'round_robin' | 'pools_knockout' | null
  message: string
}

export function listTournaments(): Promise<Tournament[]> {
  return apiRequest('/api/tournaments')
}

export function createTournament(payload: { name: string; start_date?: string | null; end_date?: string | null }): Promise<Tournament> {
  return apiRequest('/api/tournaments', {
    method: 'POST',
    body: JSON.stringify(payload),
    contentType: 'application/json',
  })
}

export function getTournament(id: number): Promise<Tournament> {
  return apiRequest(`/api/tournaments/${id}`)
}

export function updateTournament(id: number, payload: Partial<Tournament>): Promise<Tournament> {
  return apiRequest(`/api/tournaments/${id}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
    contentType: 'application/json',
  })
}

export function activateTournament(id: number): Promise<Tournament> {
  return apiRequest(`/api/tournaments/${id}/activate`, { method: 'POST' })
}

export function duplicateTournament(id: number): Promise<Tournament> {
  return apiRequest(`/api/tournaments/${id}/duplicate`, { method: 'POST' })
}

export function listCourts(id: number): Promise<Court[]> {
  return apiRequest(`/api/tournaments/${id}/courts`)
}

export function replaceCourts(id: number, courts: Court[]): Promise<Court[]> {
  return apiRequest(`/api/tournaments/${id}/courts`, {
    method: 'PUT',
    body: JSON.stringify({ courts: courts.map(({ name, is_available }) => ({ name, is_available })) }),
    contentType: 'application/json',
  })
}

export function listDivisions(id: number): Promise<Division[]> {
  return apiRequest(`/api/tournaments/${id}/divisions`)
}

export function getDivision(id: number): Promise<Division> {
  return apiRequest(`/api/divisions/${id}`)
}

export function createDivision(
  tournamentId: number,
  division: Pick<Division, 'name' | 'gender_group' | 'skill_level' | 'format' | 'priority'> &
    Partial<
      Pick<
        Division,
        | 'age_min'
        | 'age_max'
        | 'advance_per_pool'
        | 'third_place_match'
        | 'points_to_win'
        | 'win_by'
        | 'best_of'
        | 'diff_cap'
        | 'forfeit_score_winner'
        | 'forfeit_score_loser'
      >
    >,
): Promise<Division> {
  return apiRequest(`/api/tournaments/${tournamentId}/divisions`, {
    method: 'POST',
    body: JSON.stringify(division),
    contentType: 'application/json',
  })
}

export function updateDivision(id: number, division: Partial<Division>): Promise<Division> {
  return apiRequest(`/api/divisions/${id}`, {
    method: 'PATCH',
    body: JSON.stringify(division),
    contentType: 'application/json',
  })
}

export function deleteDivision(id: number): Promise<void> {
  return apiRequest(`/api/divisions/${id}`, { method: 'DELETE' })
}

export function getFormatSuggestion(id: number): Promise<FormatSuggestion> {
  return apiRequest(`/api/divisions/${id}/format-suggestion`)
}

export function listEntries(id: number): Promise<PairEntry[]> {
  return apiRequest(`/api/divisions/${id}/entries`)
}

export function addEntry(divisionId: number, playerIds: [number, number]): Promise<PairEntry> {
  return apiRequest(`/api/divisions/${divisionId}/entries`, {
    method: 'POST',
    body: JSON.stringify({ player_ids: playerIds }),
    contentType: 'application/json',
  })
}

export function updateEntry(id: number, update: Partial<Pick<PairEntry, 'paid' | 'display_name'>>): Promise<PairEntry> {
  return apiRequest(`/api/entries/${id}`, {
    method: 'PATCH',
    body: JSON.stringify(update),
    contentType: 'application/json',
  })
}

export function replaceEntryPlayer(id: number, playerId: number, slot: 1 | 2): Promise<PairEntry> {
  return apiRequest(`/api/entries/${id}/replace-player`, {
    method: 'POST',
    body: JSON.stringify({ player_id: playerId, slot }),
    contentType: 'application/json',
  })
}

export function deleteEntry(id: number): Promise<void> {
  return apiRequest(`/api/entries/${id}`, { method: 'DELETE' })
}

export type { SkillLevel }
