import { beforeEach, describe, expect, it, vi } from 'vitest'
import { apiRequest } from './client'
import {
  assignMatchToCourt,
  assignNextMatch,
  getCourtStatus,
  getScheduleEstimate,
  getScheduleQueue,
  setCourtAvailability,
  startMatch,
} from './scheduling'

vi.mock('./client', () => ({
  apiRequest: vi.fn(),
}))

describe('scheduling API', () => {
  beforeEach(() => {
    vi.resetAllMocks()
  })

  it('uses the public schedule read endpoints', async () => {
    vi.mocked(apiRequest).mockResolvedValue([])

    await getScheduleQueue(7)
    await getCourtStatus(7)
    await getScheduleEstimate(7)

    expect(apiRequest).toHaveBeenNthCalledWith(1, '/api/tournaments/7/queue')
    expect(apiRequest).toHaveBeenNthCalledWith(
      2,
      '/api/tournaments/7/courts/status',
    )
    expect(apiRequest).toHaveBeenNthCalledWith(
      3,
      '/api/tournaments/7/schedule/estimate',
    )
  })

  it('sends organizer assignment, start, and court availability requests', async () => {
    vi.mocked(apiRequest).mockResolvedValue({})

    await assignNextMatch(7, 2)
    await assignMatchToCourt(12, 3)
    await startMatch(12, 3)
    await setCourtAvailability(3, false)

    expect(apiRequest).toHaveBeenNthCalledWith(
      1,
      '/api/tournaments/7/queue/assign',
      {
        method: 'POST',
        body: JSON.stringify({ court_id: 2 }),
        contentType: 'application/json',
      },
    )
    expect(apiRequest).toHaveBeenNthCalledWith(2, '/api/matches/12/court', {
      method: 'PUT',
      body: JSON.stringify({ court_id: 3 }),
      contentType: 'application/json',
    })
    expect(apiRequest).toHaveBeenNthCalledWith(3, '/api/matches/12/start', {
      method: 'POST',
      body: JSON.stringify({ court_id: 3 }),
      contentType: 'application/json',
    })
    expect(apiRequest).toHaveBeenNthCalledWith(4, '/api/courts/3', {
      method: 'PATCH',
      body: JSON.stringify({ is_available: false }),
      contentType: 'application/json',
    })
  })
})
