import { apiDownload, apiRequest } from './client'

export interface SkillLevel {
  key: string
  label: string
  sort_order: number
}

export interface PlayerFields {
  first_name: string
  last_name: string
  nickname: string | null
  gender: 'male' | 'female'
  skill_level: string
  phone: string | null
  birth_year: number | null
  notes: string | null
}

export interface Player extends PlayerFields {
  id: number
  is_anonymized: boolean
  anonymized_at: string | null
  created_at: string
  updated_at: string
}

export interface PlayerPage {
  items: Player[]
  page: number
  page_size: number
  total: number
}

export interface ImportRow {
  row_number: number
  first_name: string | null
  last_name: string | null
  nickname: string | null
  gender: 'male' | 'female' | null
  skill_level: string | null
  phone: string | null
  birth_year: number | null
  notes: string | null
  errors: string[]
  duplicate_player_id: number | null
}

export interface ImportPreview {
  rows: ImportRow[]
  file_errors: string[]
}

export function listSkills(): Promise<SkillLevel[]> {
  return apiRequest('/api/skill-levels')
}

export function replaceSkills(levels: Array<{ key: string; label: string }>): Promise<SkillLevel[]> {
  return apiRequest('/api/skill-levels', {
    method: 'PUT',
    body: JSON.stringify({ levels }),
    contentType: 'application/json',
  })
}

export function listPlayers(query = ''): Promise<PlayerPage> {
  const search = new URLSearchParams()
  if (query.trim()) search.set('q', query.trim())
  return apiRequest(`/api/players?${search.toString()}`)
}

export function createPlayer(player: PlayerFields): Promise<Player> {
  return apiRequest('/api/players', {
    method: 'POST',
    body: JSON.stringify(player),
    contentType: 'application/json',
  })
}

export function updatePlayer(id: number, player: Partial<PlayerFields>): Promise<Player> {
  return apiRequest(`/api/players/${id}`, {
    method: 'PATCH',
    body: JSON.stringify(player),
    contentType: 'application/json',
  })
}

export function anonymizePlayer(id: number): Promise<Player> {
  return apiRequest(`/api/players/${id}`, { method: 'DELETE' })
}

export async function downloadPlayerTemplate(): Promise<void> {
  const blob = await apiDownload('/api/players/import/template')
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = 'players-template.csv'
  link.click()
  URL.revokeObjectURL(url)
}

export function previewPlayerCsv(content: string): Promise<ImportPreview> {
  return apiRequest('/api/players/import/preview', {
    method: 'POST',
    body: content,
    contentType: 'text/csv',
  })
}

export function commitPlayerImport(rows: PlayerFields[]): Promise<{ created: number }> {
  return apiRequest('/api/players/import/commit', {
    method: 'POST',
    body: JSON.stringify({ rows }),
    contentType: 'application/json',
  })
}
