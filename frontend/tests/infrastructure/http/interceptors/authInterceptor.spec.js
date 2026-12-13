import { describe, it, expect, vi, beforeEach } from 'vitest'
import setupAuthInterceptor from '@/infrastructure/http/interceptors/authInterceptor'

describe('authInterceptor.js', () => {
    let mockApiClient

    beforeEach(() => {
        // Limpiar localStorage antes de cada prueba
        localStorage.clear()

        // Mockear la estructura del cliente que espera setupAuthInterceptor
        mockApiClient = {
            interceptors: {
                request: {
                    use: vi.fn()
                },
                response: {
                    use: vi.fn()
                }
            }
        }
    })

    it('debe registrar el interceptor de request', () => {
        setupAuthInterceptor(mockApiClient)
        expect(mockApiClient.interceptors.request.use).toHaveBeenCalledOnce()
    })

    it('debe agregar el token Authorization cuando existe el token y no es ruta excluida', () => {
        setupAuthInterceptor(mockApiClient)
        const interceptorFn = mockApiClient.interceptors.request.use.mock.calls[0][0]

        // Configurar localStorage
        localStorage.setItem('token', 'fake-token-123')

        const config = { url: '/users/me', headers: {} }
        const resultConfig = interceptorFn(config)

        expect(resultConfig.headers.Authorization).toBe('Bearer fake-token-123')
    })

    it('NO debe agregar el token Authorization en ruta excluida (/auth/login)', () => {
        setupAuthInterceptor(mockApiClient)
        const interceptorFn = mockApiClient.interceptors.request.use.mock.calls[0][0]

        // Configurar localStorage
        localStorage.setItem('token', 'fake-token-123')

        const config = { url: '/auth/login', headers: {} }
        const resultConfig = interceptorFn(config)

        expect(resultConfig.headers.Authorization).toBeUndefined()
    })

    it('NO debe agregar el token si no hay un token en el localStorage', () => {
        setupAuthInterceptor(mockApiClient)
        const interceptorFn = mockApiClient.interceptors.request.use.mock.calls[0][0]

        const config = { url: '/users/me', headers: {} }
        const resultConfig = interceptorFn(config)

        expect(resultConfig.headers.Authorization).toBeUndefined()
    })

    it('debe limpiar localStorage cuando una respuesta devuelve 401 fuera de /auth/login', async () => {
        setupAuthInterceptor(mockApiClient)
        const errorHandler = mockApiClient.interceptors.response.use.mock.calls[0][1]

        localStorage.setItem('token', 'expired-token')
        localStorage.setItem('username', 'admin')
        localStorage.setItem('role', 'admin')
        localStorage.setItem('must_change_password', 'true')

        const err = { response: { status: 401 }, config: { url: '/vulns' } }
        await expect(errorHandler(err)).rejects.toEqual(err)

        expect(localStorage.getItem('token')).toBeNull()
        expect(localStorage.getItem('username')).toBeNull()
        expect(localStorage.getItem('role')).toBeNull()
        expect(localStorage.getItem('must_change_password')).toBeNull()
    })

    it('NO debe limpiar localStorage si el 401 proviene de /auth/login', async () => {
        setupAuthInterceptor(mockApiClient)
        const errorHandler = mockApiClient.interceptors.response.use.mock.calls[0][1]

        localStorage.setItem('token', 'existing-token')
        const err = { response: { status: 401 }, config: { url: '/auth/login' } }
        await expect(errorHandler(err)).rejects.toEqual(err)

        expect(localStorage.getItem('token')).toBe('existing-token')
    })
})
