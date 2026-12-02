import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { ApiError } from '../api/client'
import { useDrawStore } from './drawStore'
import * as api from '../api/drawApi'

vi.mock('../api/drawApi')

const freshState = () => ({
  status: 'in_progress',
  totalPairs: 3,
  revealedCount: 0,
  pools: [
    { key: '0', name: 'Pool A', size: 2, members: [] },
    { key: '1', name: 'Pool B', size: 1, members: [] },
  ],
})

const stepFor = (id: number, poolKey: string) => ({
  step: id,
  pair: { id, name: `Pair ${id}` },
  poolKey,
  openPoolKeys: ['0', '1'],
})

describe('drawStore', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.resetAllMocks()
    vi.mocked(api.getDraw).mockResolvedValue(freshState())
  })

  it('ignores a second reveal made while the first is in flight', async () => {
    const store = useDrawStore()
    await store.load(1)
    vi.mocked(api.revealNext).mockResolvedValue(stepFor(1, '0'))

    const [a, b] = await Promise.all([store.reveal(), store.reveal()])

    expect(api.revealNext).toHaveBeenCalledTimes(1)
    expect(a).not.toBeNull()
    expect(b).toBeNull()
  })

  it('blocks another reveal until the pending pair is committed', async () => {
    const store = useDrawStore()
    await store.load(1)
    vi.mocked(api.revealNext).mockResolvedValue(stepFor(1, '0'))

    const step = await store.reveal()
    expect(store.canReveal).toBe(false)

    store.commit(step!)
    expect(store.canReveal).toBe(true)
    expect(store.pending).toBeNull()
  })

  it('places the pair in its pool and counts it when committed', async () => {
    const store = useDrawStore()
    await store.load(1)
    vi.mocked(api.revealNext).mockResolvedValue(stepFor(7, '1'))

    const step = await store.reveal()
    store.commit(step!)

    expect(store.state!.pools[1].members.map((m) => m.id)).toEqual([7])
    expect(store.state!.revealedCount).toBe(1)
  })

  it('does not place the same pair twice if commit runs twice', async () => {
    const store = useDrawStore()
    await store.load(1)
    const step = stepFor(7, '0')

    store.commit(step)
    store.commit(step)

    expect(store.state!.pools[0].members).toHaveLength(1)
  })

  it('reports completion when every pair is placed', async () => {
    const store = useDrawStore()
    await store.load(1)

    store.commit(stepFor(1, '0'))
    store.commit(stepFor(2, '0'))
    expect(store.isComplete).toBe(false)
    store.commit(stepFor(3, '1'))

    expect(store.isComplete).toBe(true)
    expect(store.canReveal).toBe(false)
  })

  it('shows a conflict message and reloads the draw on a 409', async () => {
    const store = useDrawStore()
    await store.load(1)
    vi.mocked(api.revealNext).mockRejectedValue(
      new ApiError('Draw changed', 'draw_changed', {}, 409),
    )

    const step = await store.reveal()

    expect(step).toBeNull()
    expect(store.errorKey).toBe('draw.error.conflict')
    expect(api.getDraw).toHaveBeenCalledTimes(2)
    expect(store.pending).toBeNull()
  })

  it('treats a 404 on load as no draw yet, without an error', async () => {
    const store = useDrawStore()
    vi.mocked(api.getDraw).mockRejectedValue(
      new ApiError('No draw', 'draw_not_found', {}, 404),
    )

    await store.load(1)

    expect(store.hasDraw).toBe(false)
    expect(store.errorKey).toBeNull()
  })

  it('sends the swapped membership when two pairs swap pools', async () => {
    const store = useDrawStore()
    const loaded = freshState()
    loaded.pools[0].members = [{ id: 1, name: 'Pair 1' }, { id: 2, name: 'Pair 2' }] as never
    loaded.pools[1].members = [{ id: 3, name: 'Pair 3' }] as never
    loaded.revealedCount = 3
    vi.mocked(api.getDraw).mockResolvedValue(loaded)
    vi.mocked(api.adjustDraw).mockResolvedValue(loaded)
    await store.load(1)

    await store.swapPairs(1, '0', 3, '1')

    const sent = vi.mocked(api.adjustDraw).mock.calls[0][1]
    expect(sent[0].members.map((m) => m.id)).toEqual([3, 2])
    expect(sent[1].members.map((m) => m.id)).toEqual([1])
  })
})
