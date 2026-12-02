import { apiRequest } from './client'

export type MatchStage = 'pool' | 'knockout' | 'third_place'
export type MatchStatus = 'pending' | 'ready' | 'in_progress' | 'completed' | 'forfeited'

export interface MatchGame {
  game_number: number
  a: number
  b: number
  is_forfeit: boolean
}

export interface Match {
  id: number
  division_id: number
  stage: MatchStage
  pool_id: number | null
  round_number: number
  position: number
  entry_a_id: number | null
  entry_a_name: string | null
  entry_b_id: number | null
  entry_b_name: string | null
  source_a_match_id: number | null
  source_a_kind: 'winner' | 'loser' | null
  source_b_match_id: number | null
  source_b_kind: 'winner' | 'loser' | null
  is_bye: boolean
  status: MatchStatus
  court_id: number | null
  ready_at: string | null
  started_at: string | null
  completed_at: string | null
  winner_entry_id: number | null
  forfeit_by_entry_id: number | null
  games: MatchGame[]
}

export interface PoolEntry {
  id: number
  display_name: string
}

export interface Pool {
  id: number
  division_id: number
  name: string
  sort_order: number
  entries: PoolEntry[]
}

export interface Standing {
  entry_id: number
  display_name: string
  pool_id: number | null
  pool_name: string | null
  position: number
  wins: number
  losses: number
  win_percentage: number
  point_differential: number
  points_scored: number
  games_counted: number
  tiebreak_reason: string
}

export interface ScoreGame {
  a: number
  b: number
}

export interface ScoreEditPreview {
  match_id: number
  affected_matches: Match[]
}

export interface DivisionLockResult {
  division_id: number
  status: string
  match_count: number
}

export function getPools(divisionId: number): Promise<Pool[]> {
  return apiRequest(`/api/divisions/${divisionId}/pools`)
}

export function getStandings(divisionId: number): Promise<Standing[]> {
  return apiRequest(`/api/divisions/${divisionId}/standings`)
}

export function getDivisionMatches(divisionId: number): Promise<Match[]> {
  return apiRequest(`/api/divisions/${divisionId}/matches`)
}

export function getBracket(divisionId: number): Promise<Match[]> {
  return apiRequest(`/api/divisions/${divisionId}/bracket`)
}

export function scoreMatch(matchId: number, games: ScoreGame[]): Promise<Match> {
  return apiRequest(`/api/matches/${matchId}/score`, {
    method: 'POST',
    body: JSON.stringify({ games }),
    contentType: 'application/json',
  })
}

export function previewScoreEdit(
  matchId: number,
  games: ScoreGame[],
): Promise<ScoreEditPreview> {
  return apiRequest(`/api/matches/${matchId}/edit-score/preview`, {
    method: 'POST',
    body: JSON.stringify({ games }),
    contentType: 'application/json',
  })
}

export function editMatchScore(
  matchId: number,
  games: ScoreGame[],
  confirmRecompute: boolean,
): Promise<Match> {
  return apiRequest(`/api/matches/${matchId}/score`, {
    method: 'PUT',
    body: JSON.stringify({
      games,
      confirm_recompute: confirmRecompute,
    }),
    contentType: 'application/json',
  })
}

export function forfeitMatch(
  matchId: number,
  forfeitingEntryId: number,
): Promise<Match> {
  return apiRequest(`/api/matches/${matchId}/forfeit`, {
    method: 'POST',
    body: JSON.stringify({ forfeit_by_entry_id: forfeitingEntryId }),
    contentType: 'application/json',
  })
}

export function retireMatch(
  matchId: number,
  retiringEntryId: number,
  games: ScoreGame[],
): Promise<Match> {
  return apiRequest(`/api/matches/${matchId}/retire`, {
    method: 'POST',
    body: JSON.stringify({
      retiring_entry_id: retiringEntryId,
      games,
    }),
    contentType: 'application/json',
  })
}

export function withdrawEntry(entryId: number): Promise<void> {
  return apiRequest(`/api/entries/${entryId}/withdraw`, { method: 'POST' })
}

export function generateKnockout(divisionId: number): Promise<Match[]> {
  return apiRequest(`/api/divisions/${divisionId}/knockout/generate`, {
    method: 'POST',
  })
}

export function lockDivision(divisionId: number): Promise<DivisionLockResult> {
  return apiRequest(`/api/divisions/${divisionId}/lock`, { method: 'POST' })
}

export function unlockDivision(divisionId: number): Promise<void> {
  return apiRequest(`/api/divisions/${divisionId}/unlock`, {
    method: 'POST',
    body: JSON.stringify({ confirm: true }),
    contentType: 'application/json',
  })
}
