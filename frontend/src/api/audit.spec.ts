import { beforeEach, describe, expect, it, vi } from 'vitest'
import { apiRequest } from './client'
import { listAudit } from './audit'

vi.mock('./client', () => ({
  apiRequest: vi.fn(),
}))

describe('audit API', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    vi.mocked(apiRequest).mockResolvedValue([])
  })

  it('requests a page of filtered tournament audit events', async () => {
    await listAudit(7, { entityType: 'match', entityId: 12, page: 2 })

    expect(apiRequest).toHaveBeenCalledWith(
      '/api/tournaments/7/audit?entity_type=match&entity_id=12&page=2',
    )
  })
})
