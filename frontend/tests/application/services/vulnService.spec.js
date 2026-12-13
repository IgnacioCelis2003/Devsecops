import { describe, it, expect, vi } from 'vitest'
import vulnService from '@/application/services/vulnService'
import apiClient from '@/infrastructure/http/apiClient'

// Mock the apiClient module
vi.mock('@/infrastructure/http/apiClient', () => {
    return {
        default: {
            get: vi.fn(),
            post: vi.fn(),
        }
    }
})

describe('vulnService.js', () => {

    it('getVulns calls apiClient.get with default params when empty', async () => {
        const mockResponse = { data: [] }
        apiClient.get.mockResolvedValueOnce(mockResponse)

        const result = await vulnService.getVulns()

        expect(apiClient.get).toHaveBeenCalledWith('/vulns', {
            params: {},
            paramsSerializer: { indexes: null }
        })
        expect(result).toEqual(mockResponse)
    })

    it('getVulns calls apiClient.get with specific params', async () => {
        const mockResponse = { data: [] }
        apiClient.get.mockResolvedValueOnce(mockResponse)

        const result = await vulnService.getVulns({ limit: 50, connectionId: 2 })

        expect(apiClient.get).toHaveBeenCalledWith('/vulns', {
            params: {
                page_size: 50,
                connection_id: 2,
            },
            paramsSerializer: { indexes: null }
        })
        expect(result).toEqual(mockResponse)
    })

    it('getVulns supports server-side pagination, search and sort params', async () => {
        const mockResponse = { data: { total: 100, page: 2, page_size: 25, items: [] } }
        apiClient.get.mockResolvedValueOnce(mockResponse)

        const result = await vulnService.getVulns({
            page: 2,
            pageSize: 25,
            search: 'CVE-2023',
            sortBy: 'severity',
            sortDir: 'asc'
        })

        expect(apiClient.get).toHaveBeenCalledWith('/vulns', {
            params: {
                page: 2,
                page_size: 25,
                search: 'CVE-2023',
                sort_by: 'severity',
                sort_dir: 'asc',
            },
            paramsSerializer: { indexes: null }
        })
        expect(result).toEqual(mockResponse)
    })

    it('getVulns covers all snake_case and alternative filter parameters', async () => {
        const mockResponse = { data: [] }
        apiClient.get.mockResolvedValueOnce(mockResponse)

        const result = await vulnService.getVulns({
            page_size: 100,
            offset: 200,
            connection_id: 5,
            sort_by: 'date',
            sort_dir: 'desc',
            severity: 'CRITICAL',
            status: 'ACTIVE',
            tags: ['prod'],
            agent_name: 'srv-01',
            cve_id: 'CVE-1',
            package_name: 'openssl',
            score_min: 7.0,
            score_max: 10.0,
            date_from: '2026-01-01',
            date_to: '2026-01-31'
        })

        expect(apiClient.get).toHaveBeenCalledWith('/vulns', {
            params: {
                page_size: 100,
                offset: 200,
                connection_id: 5,
                sort_by: 'date',
                sort_dir: 'desc',
                severity: 'CRITICAL',
                status: 'ACTIVE',
                tags: ['prod'],
                agent_name: 'srv-01',
                cve_id: 'CVE-1',
                package_name: 'openssl',
                score_min: 7.0,
                score_max: 10.0,
                date_from: '2026-01-01',
                date_to: '2026-01-31'
            },
            paramsSerializer: { indexes: null }
        })
        expect(result).toEqual(mockResponse)
    })

    it('getVulns covers camelCase filters, limit clamp and dates', async () => {
        const mockResponse = { data: [] }
        apiClient.get.mockResolvedValueOnce(mockResponse)

        const result = await vulnService.getVulns({
            limit: 1000,
            agentNames: ['srv-02'],
            cveIds: ['CVE-2'],
            packageNames: ['glibc'],
            scoreMin: 4.5,
            scoreMax: 8.5,
            dateFrom: '2026-02-01',
            dateTo: '2026-02-28'
        })

        expect(apiClient.get).toHaveBeenCalledWith('/vulns', {
            params: {
                page_size: 500,
                agent_name: ['srv-02'],
                cve_id: ['CVE-2'],
                package_name: ['glibc'],
                score_min: 4.5,
                score_max: 8.5,
                date_from: '2026-02-01',
                date_to: '2026-02-28'
            },
            paramsSerializer: { indexes: null }
        })
        expect(result).toEqual(mockResponse)
    })

    it('syncVulns calls the selected connection sync endpoint', async () => {
        const mockResponse = { data: { synced: 10 } }

        apiClient.post.mockResolvedValueOnce(mockResponse)

        const result = await vulnService.syncVulns(4)

        expect(apiClient.post).toHaveBeenCalledWith('/wazuh-connections/4/sync')
        expect(result).toEqual(mockResponse)
    })

    it('syncVulns sends agent_id when an agent is selected', async () => {
        const mockResponse = { data: { synced: 1 } }

        apiClient.post.mockResolvedValueOnce(mockResponse)

        const result = await vulnService.syncVulns(4, '001')

        expect(apiClient.post).toHaveBeenCalledWith(
            '/wazuh-connections/4/sync',
            null,
            { params: { agent_id: '001' } },
        )
        expect(result).toEqual(mockResponse)
    })

    it('syncAllVulns calls /vulns/sync-all', async () => {
        const mockResponse = { data: [{ connection: 'prod', ok: true, synced: 5 }] }
        apiClient.post.mockResolvedValueOnce(mockResponse)

        const result = await vulnService.syncAllVulns()

        expect(apiClient.post).toHaveBeenCalledWith('/vulns/sync-all')
        expect(result).toEqual(mockResponse)
    })

    it('getSyncLogs calls /wazuh-connections/sync-logs with pagination and filter params', async () => {
        const mockResponse = { data: { latest: null, total: 0, page: 2, page_size: 10, items: [] } }
        apiClient.get.mockResolvedValueOnce(mockResponse)

        const result = await vulnService.getSyncLogs({ page: 2, pageSize: 10, connectionId: 3 })

        expect(apiClient.get).toHaveBeenCalledWith('/wazuh-connections/sync-logs', {
            params: { page: 2, page_size: 10, connection_id: 3 }
        })
        expect(result).toEqual(mockResponse)
    })
})
