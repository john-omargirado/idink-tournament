import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import DivisionView from './DivisionView.vue'

const setupApi = vi.hoisted(() => ({
  getDivision: vi.fn(),
  listEntries: vi.fn(),
}))
const matchesApi = vi.hoisted(() => ({
  editMatchScore: vi.fn(),
  forfeitMatch: vi.fn(),
  generateKnockout: vi.fn(),
  getBracket: vi.fn(),
  getDivisionMatches: vi.fn(),
  getPools: vi.fn(),
  getStandings: vi.fn(),
  lockDivision: vi.fn(),
  previewScoreEdit: vi.fn(),
  retireMatch: vi.fn(),
  scoreMatch: vi.fn(),
  unlockDivision: vi.fn(),
  withdrawEntry: vi.fn(),
}))

vi.mock('@/api/setup', () => setupApi)
vi.mock('@/api/matches', () => matchesApi)
vi.mock('vue-router', () => ({
  useRoute: () => ({ params: { divisionId: '4' } }),
}))

const completedMatch = {
  id: 21,
  division_id: 4,
  stage: 'pool',
  pool_id: 2,
  round_number: 1,
  position: 1,
  entry_a_id: 11,
  entry_a_name: 'Pair One',
  entry_b_id: 12,
  entry_b_name: 'Pair Two',
  source_a_match_id: null,
  source_a_kind: null,
  source_b_match_id: null,
  source_b_kind: null,
  is_bye: false,
  status: 'completed',
  court_id: 1,
  ready_at: null,
  started_at: null,
  completed_at: null,
  winner_entry_id: 11,
  forfeit_by_entry_id: null,
  games: [{ game_number: 1, a: 11, b: 8, is_forfeit: false }],
}
const dependentMatch = {
  ...completedMatch,
  id: 22,
  stage: 'knockout',
  entry_a_name: 'Pair Three',
  entry_b_name: 'Pair Four',
}

describe('DivisionView', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    setupApi.getDivision.mockResolvedValue({
      id: 4,
      tournament_id: 2,
      name: 'Open',
      format: 'pools_knockout',
      status: 'pool_play',
    })
    setupApi.listEntries.mockResolvedValue([])
    matchesApi.getPools.mockResolvedValue([])
    matchesApi.getStandings.mockResolvedValue([
      {
        entry_id: 11,
        display_name: 'Pair One',
        pool_id: null,
        pool_name: null,
        position: 1,
        wins: 2,
        losses: 0,
        win_percentage: 1,
        point_differential: 6,
        points_scored: 22,
        games_counted: 2,
        tiebreak_reason: 'Head-to-head within tied teams',
      },
    ])
    matchesApi.getDivisionMatches.mockResolvedValue([completedMatch])
    matchesApi.getBracket.mockResolvedValue([])
    matchesApi.previewScoreEdit.mockResolvedValue({
      match_id: completedMatch.id,
      affected_matches: [dependentMatch],
    })
    matchesApi.editMatchScore.mockResolvedValue(completedMatch)
    matchesApi.lockDivision.mockResolvedValue({
      division_id: 4,
      status: 'locked',
      match_count: 1,
    })
  })

  it('previews dependent matches and waits for explicit score-edit confirmation', async () => {
    const wrapper = mount(DivisionView, {
      global: { stubs: { RouterLink: true } },
    })
    await flushPromises()

    expect(wrapper.text()).toContain('Head-to-head within tied teams')
    const editButton = wrapper
      .findAll('button')
      .find((button) => button.text() === 'Edit score')
    expect(editButton).toBeDefined()
    await editButton!.trigger('click')

    const saveButton = wrapper
      .findAll('button')
      .find((button) => button.text() === 'Save')
    expect(saveButton).toBeDefined()
    await saveButton!.trigger('click')
    await flushPromises()

    expect(matchesApi.previewScoreEdit).toHaveBeenCalledWith(21, [{ a: 11, b: 8 }])
    expect(wrapper.text()).toContain('Pair Three vs Pair Four')
    expect(matchesApi.editMatchScore).not.toHaveBeenCalled()

    const confirmButton = wrapper
      .findAll('button')
      .find((button) => button.text() === 'Confirm edit and recompute')
    expect(confirmButton).toBeDefined()
    await confirmButton!.trigger('click')
    await flushPromises()

    expect(matchesApi.editMatchScore).toHaveBeenCalledWith(
      21,
      [{ a: 11, b: 8 }],
      true,
    )
  })

  it('confirms and locks a round-robin division', async () => {
    setupApi.getDivision.mockResolvedValue({
      id: 4,
      tournament_id: 2,
      name: 'Open',
      format: 'round_robin',
      status: 'setup',
    })
    setupApi.listEntries.mockResolvedValue([
      { id: 11, display_name: 'Pair One' },
      { id: 12, display_name: 'Pair Two' },
    ])
    const confirm = vi.spyOn(window, 'confirm').mockReturnValue(true)
    const wrapper = mount(DivisionView, {
      global: { stubs: { RouterLink: true } },
    })
    await flushPromises()

    const lockButton = wrapper
      .findAll('button')
      .find((button) => button.text() === 'Lock division and generate matches')
    expect(lockButton).toBeDefined()
    await lockButton!.trigger('click')
    await flushPromises()

    expect(confirm).toHaveBeenCalled()
    expect(matchesApi.lockDivision).toHaveBeenCalledWith(4)
    confirm.mockRestore()
  })
})
