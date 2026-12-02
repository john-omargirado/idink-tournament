import { createPinia, setActivePinia } from 'pinia'
import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '@/api/client'
import DrawView from './DrawView.vue'

const setupApi = vi.hoisted(() => ({
  getDivision: vi.fn(),
  listDivisions: vi.fn(),
}))
const drawApi = vi.hoisted(() => ({
  getDraw: vi.fn(),
  startDraw: vi.fn(),
  revealNext: vi.fn(),
  revealAll: vi.fn(),
  restartDraw: vi.fn(),
  adjustDraw: vi.fn(),
  lockDivision: vi.fn(),
}))

vi.mock('@/api/setup', () => setupApi)
vi.mock('@/api/drawApi', () => drawApi)
vi.mock('vue-router', () => ({
  useRoute: () => ({ params: { divisionId: '4' } }),
}))

describe('DrawView', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.resetAllMocks()
    drawApi.getDraw.mockRejectedValue(new ApiError('missing', 'not_found', {}, 404))
    setupApi.getDivision.mockResolvedValue({
      id: 4,
      tournament_id: 2,
      priority: 1,
      format: 'pools_knockout',
    })
    setupApi.listDivisions.mockResolvedValue([])
  })

  it('keeps draw sound disabled by default', async () => {
    const wrapper = mount(DrawView, {
      global: { stubs: { RouterLink: true } },
    })
    await flushPromises()

    const soundLabel = wrapper
      .findAll('label')
      .find((label) => label.text().includes('Play draw sound'))
    expect(soundLabel).toBeDefined()
    expect((soundLabel!.get('input').element as HTMLInputElement).checked).toBe(false)
  })
})
