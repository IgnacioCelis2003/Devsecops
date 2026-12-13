import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import SyncWazuh from '@/presentation/views/SyncWazuh.vue'
import vulnService from '@/application/services/vulnService'
import wazuhService from '@/application/services/wazuhService'

vi.mock('@/application/services/vulnService', () => ({
  default: {
    syncVulns: vi.fn(),
    syncAllVulns: vi.fn(),
    getSyncLogs: vi.fn(),
  },
}))

vi.mock('@/application/services/wazuhService', () => ({
  default: {
    getConnections: vi.fn(),
  },
}))

const mockConnections = [
  { id: 1, name: 'Wazuh Prod', is_active: true },
  { id: 2, name: 'Wazuh Lab', is_active: true },
]

const nowIso = new Date().toISOString()

const mockLogsResponse = {
  latest: {
    id: 10,
    connection_id: 1,
    connection_name: 'Wazuh Prod',
    user_id: 1,
    username: 'admin',
    status: 'SUCCESS',
    synced_count: 150,
    details: '150 vulnerabilidades sincronizadas',
    created_at: nowIso,
  },
  total: 12,
  page: 1,
  page_size: 10,
  items: [
    {
      id: 10,
      connection_id: 1,
      connection_name: 'Wazuh Prod',
      user_id: 1,
      username: 'admin',
      status: 'SUCCESS',
      synced_count: 150,
      details: '150 vulnerabilidades sincronizadas',
      created_at: nowIso,
    },
    {
      id: 9,
      connection_id: 2,
      connection_name: 'Wazuh Lab',
      user_id: 1,
      username: 'admin',
      status: 'ERROR',
      synced_count: 0,
      details: 'No se pudo consultar Wazuh',
      created_at: new Date(Date.now() - 5 * 60 * 1000).toISOString(),
    },
  ],
}

describe('SyncWazuh.vue', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    wazuhService.getConnections.mockResolvedValue({ data: mockConnections })
    vulnService.getSyncLogs.mockResolvedValue({ data: mockLogsResponse })
  })

  it('loads connections and sync logs on mount and renders latest summary', async () => {
    const wrapper = mount(SyncWazuh)
    await flushPromises()

    expect(wazuhService.getConnections).toHaveBeenCalledTimes(1)
    expect(vulnService.getSyncLogs).toHaveBeenCalledWith({ page: 1, pageSize: 10 })
    expect(wrapper.text()).toContain('Wazuh Prod')
    expect(wrapper.text()).toContain('admin')
    expect(wrapper.text()).toContain('Hace menos de 1 minuto')
    expect(wrapper.findAll('tbody tr')).toHaveLength(2)
  })

  it('renders empty state when no sync logs exist', async () => {
    vulnService.getSyncLogs.mockResolvedValueOnce({
      data: { latest: null, total: 0, page: 1, page_size: 10, items: [] },
    })

    const wrapper = mount(SyncWazuh)
    await flushPromises()

    expect(wrapper.text()).toContain('Aún no se han registrado sincronizaciones')
    expect(wrapper.text()).toContain('No hay registros de sincronización')
  })

  it('syncs selected connection and reloads logs', async () => {
    vulnService.syncVulns.mockResolvedValueOnce({
      data: { synced: 42, connection: 'Wazuh Prod' },
    })

    const wrapper = mount(SyncWazuh)
    await flushPromises()

    await wrapper.find('.btn-sync-one').trigger('click')
    await flushPromises()

    expect(vulnService.syncVulns).toHaveBeenCalledWith(1)
    expect(wrapper.text()).toContain('Sincronización completada en Wazuh Prod: 42 vulnerabilidades procesadas.')
    expect(vulnService.getSyncLogs).toHaveBeenCalledTimes(2)
  })

  it('shows error banner when single sync fails', async () => {
    vulnService.syncVulns.mockRejectedValueOnce({
      response: { data: { detail: 'No se pudo consultar Wazuh' } },
    })

    const wrapper = mount(SyncWazuh)
    await flushPromises()

    await wrapper.find('.btn-sync-one').trigger('click')
    await flushPromises()

    expect(wrapper.text()).toContain('No se pudo consultar Wazuh')
  })

  it('syncs all connections and reports success and partial failure', async () => {
    vulnService.syncAllVulns.mockResolvedValueOnce({
      data: [
        { connection: 'Wazuh Prod', ok: true, synced: 10 },
        { connection: 'Wazuh Lab', ok: true, synced: 5 },
      ],
    })

    const wrapper = mount(SyncWazuh)
    await flushPromises()

    await wrapper.find('.btn-sync-all').trigger('click')
    await flushPromises()

    expect(vulnService.syncAllVulns).toHaveBeenCalledTimes(1)
    expect(wrapper.text()).toContain('Sincronización masiva completada (2 conexión(es) actualizadas).')

    vulnService.syncAllVulns.mockResolvedValueOnce({
      data: [
        { connection: 'Wazuh Prod', ok: true, synced: 10 },
        { connection: 'Wazuh Lab', ok: false, error: 'Error' },
      ],
    })
    await wrapper.find('.btn-sync-all').trigger('click')
    await flushPromises()

    expect(wrapper.text()).toContain('1 exitosa(s), 1 con error')
  })

  it('filters sync logs by connection and supports pagination', async () => {
    const wrapper = mount(SyncWazuh)
    await flushPromises()

    const filterSelect = wrapper.find('.filter-select')
    await filterSelect.setValue('2')
    await flushPromises()

    expect(vulnService.getSyncLogs).toHaveBeenLastCalledWith({
      page: 1,
      pageSize: 10,
      connectionId: 2,
    })

    // Pagination next page
    const pageButtons = wrapper.findAll('.btn-page')
    await pageButtons[1].trigger('click')
    await flushPromises()

    expect(vulnService.getSyncLogs).toHaveBeenLastCalledWith({
      page: 2,
      pageSize: 10,
      connectionId: 2,
    })
  })

  it('formats relative time across minutes, hours, and days', async () => {
    const wrapper = mount(SyncWazuh)
    await flushPromises()

    expect(wrapper.vm.formatRelativeTime(new Date(Date.now() - 65 * 1000).toISOString())).toBe('Hace 1 minuto')
    expect(wrapper.vm.formatRelativeTime(new Date(Date.now() - 5 * 60 * 1000 - 5000).toISOString())).toBe('Hace 5 minutos')
    expect(wrapper.vm.formatRelativeTime(new Date(Date.now() - 3600 * 1000 - 5000).toISOString())).toBe('Hace 1 hora')
    expect(wrapper.vm.formatRelativeTime(new Date(Date.now() - 3 * 3600 * 1000 - 5000).toISOString())).toBe('Hace 3 horas')
    expect(wrapper.vm.formatRelativeTime(new Date(Date.now() - 86400 * 1000 - 5000).toISOString())).toBe('Hace 1 día')
    expect(wrapper.vm.formatRelativeTime(new Date(Date.now() - 4 * 86400 * 1000 - 5000).toISOString())).toBe('Hace 4 días')
    expect(wrapper.vm.formatRelativeTime(null)).toBe('N/A')
    wrapper.unmount()
  })
})
