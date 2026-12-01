import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import AboutView from './AboutView.vue'

const getAbout = vi.fn()

vi.mock('@/api/system', () => ({
  getAbout: () => getAbout(),
}))

describe('AboutView', () => {
  beforeEach(() => {
    getAbout.mockReset()
  })

  it('shows the version, schema version, and bundled changelog', async () => {
    getAbout.mockResolvedValue({
      version: '0.1.0',
      schema_version: 2,
      changelog: 'Initial release',
    })

    const wrapper = mount(AboutView)
    await flushPromises()

    expect(wrapper.text()).toContain('0.1.0')
    expect(wrapper.text()).toContain('2')
    expect(wrapper.text()).toContain('Initial release')
  })

  it('shows a translated error when app information is unavailable', async () => {
    getAbout.mockRejectedValue(new Error('offline'))

    const wrapper = mount(AboutView)
    await flushPromises()

    expect(wrapper.text()).toContain('App information could not be loaded.')
  })
})
