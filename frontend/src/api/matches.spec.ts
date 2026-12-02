import { beforeEach, describe, expect, it, vi } from 'vitest'
import { apiRequest } from './client'
import {
  editMatchScore,
  forfeitMatch,
  generateKnockout,
  getBracket,
  getDivisionMatches,
  getPools,
  getStandings,
  lockDivision,
  previewScoreEdit,
  retireMatch,
  scoreMatch,
  unlockDivision,
  withdrawEntry,
} from './matches'

vi.mock('./client', () => ({
  apiRequest: vi.fn(),
}))

describe('matches API', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    vi.mocked(apiRequest).mockResolvedValue([])
  })

  it('uses the division read endpoints', async () => {
    await getPools(5)
    await getStandings(5)
    await getDivisionMatches(5)
    await getBracket(5)

    expect(apiRequest).toHaveBeenNthCalledWith(1, '/api/divisions/5/pools')
    expect(apiRequest).toHaveBeenNthCalledWith(2, '/api/divisions/5/standings')
    expect(apiRequest).toHaveBeenNthCalledWith(3, '/api/divisions/5/matches')
    expect(apiRequest).toHaveBeenNthCalledWith(4, '/api/divisions/5/bracket')
  })

  it('sends scores, edit confirmation, forfeit, and retirement payloads', async () => {
    const games = [{ a: 11, b: 8 }]

    await scoreMatch(9, games)
    await previewScoreEdit(9, games)
    await editMatchScore(9, games, true)
    await forfeitMatch(9, 20)
    await retireMatch(9, 20, games)

    expect(apiRequest).toHaveBeenNthCalledWith(1, '/api/matches/9/score', {
      method: 'POST',
      body: JSON.stringify({ games }),
      contentType: 'application/json',
    })
    expect(apiRequest).toHaveBeenNthCalledWith(
      2,
      '/api/matches/9/edit-score/preview',
      {
        method: 'POST',
        body: JSON.stringify({ games }),
        contentType: 'application/json',
      },
    )
    expect(apiRequest).toHaveBeenNthCalledWith(3, '/api/matches/9/score', {
      method: 'PUT',
      body: JSON.stringify({ games, confirm_recompute: true }),
      contentType: 'application/json',
    })
    expect(apiRequest).toHaveBeenNthCalledWith(4, '/api/matches/9/forfeit', {
      method: 'POST',
      body: JSON.stringify({ forfeit_by_entry_id: 20 }),
      contentType: 'application/json',
    })
    expect(apiRequest).toHaveBeenNthCalledWith(5, '/api/matches/9/retire', {
      method: 'POST',
      body: JSON.stringify({ retiring_entry_id: 20, games }),
      contentType: 'application/json',
    })
  })

  it('sends division progression and withdrawal requests', async () => {
    await generateKnockout(5)
    await lockDivision(5)
    await unlockDivision(5)
    await withdrawEntry(20)

    expect(apiRequest).toHaveBeenNthCalledWith(
      1,
      '/api/divisions/5/knockout/generate',
      { method: 'POST' },
    )
    expect(apiRequest).toHaveBeenNthCalledWith(2, '/api/divisions/5/lock', {
      method: 'POST',
    })
    expect(apiRequest).toHaveBeenNthCalledWith(3, '/api/divisions/5/unlock', {
      method: 'POST',
      body: JSON.stringify({ confirm: true }),
      contentType: 'application/json',
    })
    expect(apiRequest).toHaveBeenNthCalledWith(
      4,
      '/api/entries/20/withdraw',
      { method: 'POST' },
    )
  })
})
