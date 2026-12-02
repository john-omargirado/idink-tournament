import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import CourtBoardView from './CourtBoardView.vue'

const schedulingApi = vi.hoisted(() => ({
  assignMatchToCourt: vi.fn(),
  assignNextMatch: vi.fn(),
  getCourtStatus: vi.fn(),
  getScheduleEstimate: vi.fn(),
  getScheduleQueue: vi.fn(),
  setCourtAvailability: vi.fn(),
  startMatch: vi.fn(),
}))

vi.mock('@/api/scheduling', () => schedulingApi)
vi.mock('vue-router', () => ({
  useRoute: () => ({ params: { id: '9' } }),
}))

describe('CourtBoardView', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    schedulingApi.getScheduleQueue.mockResolvedValue({
      tournament_id: 9,
      items: [
        {
          match: {
            id: 12,
            division_id: 4,
            stage: 'pool',
            round_number: 1,
            position: 1,
            entry_a_name: 'Pair One',
            entry_b_name: 'Pair Two',
            status: 'ready',
            court_id: null,
            started_at: null,
            completed_at: null,
          },
          division_name: 'Open',
          division_priority: 1,
          waiting_reason: null,
          blocked_player_name: null,
          available_at: null,
          can_assign: true,
        },
      ],
    })
    schedulingApi.getCourtStatus.mockResolvedValue([
      {
        id: 1,
        tournament_id: 9,
        name: 'Court 1',
        sort_order: 1,
        is_available: false,
        state: 'unavailable',
        match: {
          id: 11,
          division_id: 4,
          stage: 'pool',
          round_number: 1,
          position: 2,
          entry_a_name: 'Pair Three',
          entry_b_name: 'Pair Four',
          status: 'in_progress',
          court_id: 1,
          started_at: '2026-01-01T10:00:00+00:00',
          completed_at: null,
        },
        available_at: null,
      },
    ])
    schedulingApi.getScheduleEstimate.mockResolvedValue({
      tournament_id: 9,
      remaining_matches: 2,
      available_courts: 0,
      estimated_finish_at: null,
      closing_time: null,
      exceeds_closing_time: false,
    })
    schedulingApi.assignNextMatch.mockResolvedValue({})
    schedulingApi.setCourtAvailability.mockResolvedValue({})
  })

  it('shows an active match on a disabled court and can assign the next match', async () => {
    const wrapper = mount(CourtBoardView, {
      global: { stubs: { RouterLink: true } },
    })
    await flushPromises()

    expect(wrapper.text()).toContain('Pair Three vs Pair Four')
    expect(wrapper.text()).toContain('Unavailable')

    await wrapper.get('button.btn-primary').trigger('click')
    await flushPromises()

    expect(schedulingApi.assignNextMatch).toHaveBeenCalledWith(9, undefined)
    expect(schedulingApi.getCourtStatus).toHaveBeenCalledTimes(2)
  })
})
