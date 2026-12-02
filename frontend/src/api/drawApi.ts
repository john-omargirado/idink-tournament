import { apiRequest } from './client'

export interface PairRef {
  id: number
  name: string
}

export interface DrawPool {
  key: string
  name: string
  size: number
  members: PairRef[]
}

export interface DrawState {
  status: string
  pools: DrawPool[]
  revealedCount: number
  totalPairs: number
}

export interface RevealStep {
  step: number
  pair: PairRef
  poolKey: string
  openPoolKeys: string[]
}

interface DrawEntryResponse {
  id: number
  display_name: string
}

interface DrawPoolResponse {
  pool_index: number
  name: string
  size: number
  entries: DrawEntryResponse[]
}

interface DrawProgressResponse {
  draft_id: number
  status: string
  pool_count: number
  pool_sizes: number[]
  revealed_count: number
  remaining_count: number
  steps: DrawStepResponse[]
  pools: DrawPoolResponse[]
}

interface DrawStepResponse {
  step: number
  entry: DrawEntryResponse
  pool_index: number
  pool_name: string
  open_pools: string[]
}

interface DrawAdjustResponse {
  pools: number[][]
}

interface DivisionLockResponse {
  division_id: number
  status: string
  match_count: number
}

function toPair(entry: DrawEntryResponse): PairRef {
  return { id: entry.id, name: entry.display_name }
}

function keyForPoolName(name: string): string {
  const match = /^Pool ([A-Z])$/.exec(name)
  if (!match) throw new Error(`Unexpected pool name: ${name}`)
  return String(match[1].charCodeAt(0) - 'A'.charCodeAt(0))
}

export function normalizeState(raw: DrawProgressResponse): DrawState {
  return {
    status: raw.status,
    pools: raw.pools.map((pool) => ({
      key: String(pool.pool_index),
      name: pool.name,
      size: pool.size,
      members: pool.entries.map(toPair),
    })),
    revealedCount: raw.revealed_count,
    totalPairs: raw.pool_sizes.reduce((total, size) => total + size, 0),
  }
}

export function normalizeStep(raw: DrawStepResponse): RevealStep {
  return {
    step: raw.step,
    pair: toPair(raw.entry),
    poolKey: String(raw.pool_index),
    openPoolKeys: raw.open_pools.map(keyForPoolName),
  }
}

const path = (divisionId: number, tail: string) => `/api/divisions/${divisionId}${tail}`

export async function getDraw(divisionId: number): Promise<DrawState> {
  return normalizeState(await apiRequest<DrawProgressResponse>(path(divisionId, '/draw')))
}

export async function startDraw(divisionId: number): Promise<DrawState> {
  return normalizeState(
    await apiRequest<DrawProgressResponse>(path(divisionId, '/draw/start'), {
      method: 'POST',
    }),
  )
}

export async function revealNext(divisionId: number): Promise<RevealStep> {
  return normalizeStep(
    await apiRequest<DrawStepResponse>(path(divisionId, '/draw/reveal-next'), {
      method: 'POST',
    }),
  )
}

export async function revealAll(divisionId: number): Promise<DrawState> {
  return normalizeState(
    await apiRequest<DrawProgressResponse>(path(divisionId, '/draw/reveal-all'), {
      method: 'POST',
    }),
  )
}

export async function restartDraw(divisionId: number): Promise<DrawState> {
  return normalizeState(
    await apiRequest<DrawProgressResponse>(path(divisionId, '/draw/restart'), {
      method: 'POST',
      body: JSON.stringify({ confirm: true }),
      contentType: 'application/json',
    }),
  )
}

export async function adjustDraw(divisionId: number, pools: DrawPool[]): Promise<DrawState> {
  const payload: DrawAdjustResponse = {
    pools: pools.map((pool) => pool.members.map((member) => member.id)),
  }
  return normalizeState(
    await apiRequest<DrawProgressResponse>(path(divisionId, '/draw/adjust'), {
      method: 'PUT',
      body: JSON.stringify(payload),
      contentType: 'application/json',
    }),
  )
}

export async function lockDivision(divisionId: number): Promise<DivisionLockResponse> {
  return apiRequest<DivisionLockResponse>(path(divisionId, '/lock'), {
    method: 'POST',
  })
}
