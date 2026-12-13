import { createRouter, createWebHistory } from 'vue-router'
import Login from '../views/Login.vue'
import Dashboard from '../views/Dashboard.vue'
import ConfigUser from '../views/ConfigUser.vue'
import ConfigWazuh from '../views/ConfigWazuh.vue'
import SyncWazuh from '../views/SyncWazuh.vue'
import ChangePassword from '../views/ChangePassword.vue'
import NotFound from '../views/NotFound.vue'
import userService from '../../application/services/userService'


const routes = [
  { path: '/', name: 'Login', component: Login },
  { path: '/login', name: 'LoginRoute', component: Login },
  { path: '/dashboard', name: 'Dashboard', component: Dashboard, meta: { requiresAuth: true } },
  { path: '/config-user', name: 'ConfigUser', component: ConfigUser, meta: { requiresAuth: true, requiresAdmin: true } },
  { path: '/config-wazuh', name: 'ConfigWazuh', component: ConfigWazuh, meta: { requiresAuth: true, requiresAdmin: true } },
  { path: '/sync', name: 'SyncWazuh', component: SyncWazuh, meta: { requiresAuth: true, requiresAdmin: true } },
  { path: '/change-password', name: 'ChangePassword', component: ChangePassword, meta: { requiresAuth: true } },
  { path: '/:pathMatch(.*)*', name: 'NotFound', component: NotFound },
]

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes
})

router.beforeEach(async (to, from) => {
  const token = localStorage.getItem('token')
  const requiresAuth = to.matched.some(record => record.meta.requiresAuth)

  if (to.matched.length === 0) {
    return '/login'
  }

  if (requiresAuth && !token) {
    return '/login'
  }

  if (token && (to.path === '/login' || to.path === '/')) {
    return '/dashboard'
  }

  // Si hay token, preguntamos SIEMPRE al backend
  if (token) {
    try {
      const userMeRes = await userService.getUserMe()
      const user = userMeRes.data

      if (user.username) {
        localStorage.setItem('username', user.username)
      }
      if (user.role) {
        localStorage.setItem('role', user.role)
      }

      // Si sigue con contraseña por defecto, solo puede entrar a change-password
      if (user.is_default_password) {
        localStorage.setItem('must_change_password', 'true')
        if (to.path !== '/change-password') {
          sessionStorage.setItem(
            'force_password_message',
            'Para continuar, debes cambiar tu contraseña obligatoriamente.'
          )
          return '/change-password'
        }
      } else {
        localStorage.removeItem('must_change_password')
      }

      // Proteger rutas exclusivas de administrador
      const requiresAdmin = to.matched.some(record => record.meta.requiresAdmin)
      if (requiresAdmin && user.role !== 'admin') {
        sessionStorage.setItem(
          'access_denied_message',
          'No tienes permisos de administrador para acceder a esta sección.'
        )
        return '/dashboard'
      }

      return true
    } catch (error) {
      // Si falla getUserMe, token inválido/expirado o backend no responde
      localStorage.removeItem('token')
      localStorage.removeItem('username')
      localStorage.removeItem('role')
      localStorage.removeItem('must_change_password')
      return '/login'
    }
  }

  return true
})

export default router
