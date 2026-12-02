import { beforeEach, describe, expect, it, vi } from 'vitest'
import { apiRequest } from './client'
import {
  adjustDraw,
  normalizeState,
  normalizeStep,
  revealNext,
  startDraw,
  type DrawPool,
} from './drawApi'

vi.mock('./client', () => ({
  apiRequest: vi.fn(),
}))

const drawResponse = {
  draft_id: 14,
  status: 'in_progress',
  pool_count: 3,
  pool_sizes: [3, 2, 2],
  revealed_count: 1,
  remaining_count: 6,
  steps: [
    {
      step: 1,
      entry: { id: 8, display_name: 'Pair Eight' },
      pool_index: 1,
      pool_name: 'Pool B',
      open_pools: ['Pool A', 'Pool B', 'Pool C'],
    },
  ],
  pools: [
    { pool_index: 0, name: 'Pool A', size: 3, entries: [] },
    {
      pool_index: 1,
      name: 'Pool B',
      size: 2,
      entries: [{ id: 8, display_name: 'Pair Eight' }],
    },
    { pool_index: 2, name: 'Pool C', size: 2, entries: [] },
  ],
}

describe('drawApi', () => {
  beforeEach(() => {
    vi.resetAllMocks()
  })

  it('normalizes the exact draw-progress response without exposing hidden steps', () => {
    expect(normalizeState(drawResponse)).toEqual({
      status: 'in_progress',
      revealedCount: 1,
      totalPairs: 7,
      pools: [
        { key: '0', name: 'Pool A', size: 3, members: [] },
        {
          key: '1',
          name: 'Pool B',
          size: 2,
          members: [{ id: 8, name: 'Pair Eight' }],
        },
        { key: '2', name: 'Pool C', size: 2, members: [] },
      ],
    })
  })

  it('normalizes reveal-next pool indexes and open pool names', () => {
    expect(normalizeStep(drawResponse.steps[0])).toEqual({
      step: 1,
      pair: { id: 8, name: 'Pair Eight' },
      poolKey: '1',
      openPoolKeys: ['0', '1', '2'],
    })
  })

  it('calls the backend start route through the existing request helper', async () => {
    vi.mocked(apiRequest).mockResolvedValue(drawResponse)

    await startDraw(22)

    expect(apiRequest).toHaveBeenCalledWith('/api/divisions/22/draw/start', {
      method: 'POST',
    })
  })

  it('calls the exact reveal-next route and normalizes its response', async () => {
    vi.mocked(apiRequest).mockResolvedValue(drawResponse.steps[0])

    await expect(revealNext(22)).resolves.toEqual({
      step: 1,
      pair: { id: 8, name: 'Pair Eight' },
      poolKey: '1',
      openPoolKeys: ['0', '1', '2'],
    })
    expect(apiRequest).toHaveBeenCalledWith('/api/divisions/22/draw/reveal-next', {
      method: 'POST',
    })
  })

  it('sends adjusted membership as arrays of entry ids', async () => {
    vi.mocked(apiRequest).mockResolvedValue(drawResponse)
    const pools: DrawPool[] = [
      {
        key: '0',
        name: 'Pool A',
        size: 3,
        members: [{ id: 1, name: 'Pair One' }],
      },
      {
        key: '1',
        name: 'Pool B',
        size: 2,
        members: [{ id: 2, name: 'Pair Two' }],
      },
    ]

    await adjustDraw(22, pools)

    expect(apiRequest).toHaveBeenCalledWith('/api/divisions/22/draw/adjust', {
      method: 'PUT',
      body: JSON.stringify({ pools: [[1], [2]] }),
      contentType: 'application/json',
    })
  })
})
