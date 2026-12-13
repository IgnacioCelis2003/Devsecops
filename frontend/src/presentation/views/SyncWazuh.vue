<template>
  <div class="sync-page fade-in">
    <div v-if="error" class="alert alert-danger fade-in" role="alert">
      {{ error }}
    </div>
    <div v-if="successMessage" class="alert alert-success fade-in" role="status">
      {{ successMessage }}
    </div>

    <!-- ====================================================================== -->
    <!-- SECCIÓN 1: CONTROL DE SINCRONIZACIÓN                                   -->
    <!-- ====================================================================== -->
    <section class="card sync-control-card">
      <div class="section-header">
        <div>
          <h2 class="section-title">Ejecutar Sincronización</h2>
          <p class="section-subtitle">
            Actualiza el inventario de vulnerabilidades desde tus instancias de Wazuh configuradas.
          </p>
        </div>
      </div>

      <div class="sync-actions-bar">
        <div class="selector-group">
          <label for="sync-connection-select" class="form-label">Conexión Wazuh</label>
          <select
            id="sync-connection-select"
            v-model="selectedConnection"
            class="form-input sync-select"
            :disabled="syncing || !connections.length"
            aria-label="Conexión Wazuh a sincronizar"
          >
            <option value="">Selecciona una conexión</option>
            <option
              v-for="conn in connections"
              :key="conn.id"
              :value="conn.id"
              :disabled="!conn.is_active"
            >
              {{ conn.name }}{{ conn.is_active ? '' : ' (Inactiva)' }}
            </option>
          </select>
        </div>

        <div class="buttons-group">
          <button
            type="button"
            class="btn btn-primary btn-sync-one"
            :disabled="syncing || !selectedConnection"
            @click="syncSelectedConnection"
          >
            <svg v-if="syncingMode === 'one'" class="spin" xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="12" y1="2" x2="12" y2="6"></line><line x1="12" y1="18" x2="12" y2="22"></line><line x1="4.93" y1="4.93" x2="7.76" y2="7.76"></line><line x1="16.24" y1="16.24" x2="19.07" y2="19.07"></line><line x1="2" y1="12" x2="6" y2="12"></line><line x1="18" y1="12" x2="22" y2="12"></line><line x1="4.93" y1="19.07" x2="7.76" y2="16.24"></line><line x1="18" y1="7.76" x2="19.07" y2="4.93"></line></svg>
            <svg v-else xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21.5 2v6h-6M21.34 15.57a10 10 0 1 1-.59-9.5l1.75 1.93"></path></svg>
            {{ syncingMode === 'one' ? 'Sincronizando...' : 'Sincronizar conexión' }}
          </button>

          <button
            type="button"
            class="btn btn-secondary btn-sync-all"
            :disabled="syncing || !connections.length"
            @click="syncAllConnections"
          >
            <svg v-if="syncingMode === 'all'" class="spin" xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="12" y1="2" x2="12" y2="6"></line><line x1="12" y1="18" x2="12" y2="22"></line><line x1="4.93" y1="4.93" x2="7.76" y2="7.76"></line><line x1="16.24" y1="16.24" x2="19.07" y2="19.07"></line><line x1="2" y1="12" x2="6" y2="12"></line><line x1="18" y1="12" x2="22" y2="12"></line><line x1="4.93" y1="19.07" x2="7.76" y2="16.24"></line><line x1="18" y1="7.76" x2="19.07" y2="4.93"></line></svg>
            {{ syncingMode === 'all' ? 'Sincronizando todas...' : 'Sincronizar todas' }}
          </button>
        </div>
      </div>
    </section>

    <!-- ====================================================================== -->
    <!-- SECCIÓN 2: RESUMEN DE ÚLTIMA SINCRONIZACIÓN                            -->
    <!-- ====================================================================== -->
    <section class="card latest-sync-card">
      <div class="section-header">
        <h2 class="section-title">Última Sincronización</h2>
        <span v-if="latestLog" class="badge" :class="latestLog.status === 'SUCCESS' ? 'badge-success' : 'badge-error'">
          {{ latestLog.status === 'SUCCESS' ? 'Exitosa' : 'Error' }}
        </span>
      </div>

      <div v-if="latestLog" class="latest-grid">
        <div class="latest-metric">
          <span class="metric-label">Tiempo transcurrido</span>
          <span class="metric-value highlight">{{ formatRelativeTime(latestLog.created_at) }}</span>
          <span class="metric-sub">{{ formatExactDate(latestLog.created_at) }}</span>
        </div>

        <div class="latest-metric">
          <span class="metric-label">Conexión Wazuh</span>
          <span class="metric-value">{{ latestLog.connection_name }}</span>
          <span class="metric-sub">{{ latestLog.details || `${latestLog.synced_count} vulnerabilidades` }}</span>
        </div>

        <div class="latest-metric">
          <span class="metric-label">Ejecutada por</span>
          <span class="metric-value">{{ latestLog.username }}</span>
          <span class="metric-sub">Auditoría registrada</span>
        </div>
      </div>

      <div v-else class="empty-latest">
        Aún no se han registrado sincronizaciones. Selecciona una conexión arriba y presiona <strong>Sincronizar conexión</strong>.
      </div>
    </section>

    <!-- ====================================================================== -->
    <!-- SECCIÓN 3: HISTORIAL DE SINCRONIZACIONES (AUDIT LOG PAGINADO)          -->
    <!-- ====================================================================== -->
    <section class="card history-card">
      <div class="history-header">
        <div>
          <h2 class="section-title">Historial de Sincronizaciones</h2>
          <p class="section-subtitle">Registro auditable de todas las ejecuciones realizadas ({{ totalLogs }} en total).</p>
        </div>

        <div class="history-controls">
          <select
            v-model="filterConnectionId"
            class="form-input filter-select"
            aria-label="Filtrar historial por conexión Wazuh"
            @change="onFilterChange"
          >
            <option value="">Todas las conexiones</option>
            <option v-for="conn in connections" :key="conn.id" :value="conn.id">
              {{ conn.name }}
            </option>
          </select>

          <button
            type="button"
            class="btn btn-secondary btn-refresh-logs"
            :disabled="loadingLogs"
            @click="fetchSyncLogs(currentPage)"
          >
            Actualizar
          </button>
        </div>
      </div>

      <div v-if="loadingLogs && !logs.length" class="empty-state">Cargando historial de sincronizaciones...</div>

      <div v-else-if="!logs.length" class="empty-state">
        No hay registros de sincronización para el filtro seleccionado.
      </div>

      <div v-else class="table-wrapper" :class="{ 'is-loading': loadingLogs }">
        <table>
          <thead>
            <tr>
              <th>Fecha y tiempo transcurrido</th>
              <th>Conexión Wazuh</th>
              <th>Usuario</th>
              <th>Estado</th>
              <th>Resultado</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="item in logs" :key="item.id">
              <td>
                <div class="cell-primary">{{ formatRelativeTime(item.created_at) }}</div>
                <div class="cell-secondary">{{ formatExactDate(item.created_at) }}</div>
              </td>
              <td class="cell-primary">{{ item.connection_name }}</td>
              <td>{{ item.username }}</td>
              <td>
                <span class="badge" :class="item.status === 'SUCCESS' ? 'badge-success' : 'badge-error'">
                  {{ item.status === 'SUCCESS' ? 'Exitosa' : 'Error' }}
                </span>
              </td>
              <td>{{ item.details || `${item.synced_count} vulnerabilidades sincronizadas` }}</td>
            </tr>
          </tbody>
        </table>
      </div>

      <div v-if="totalPages > 1" class="pagination-bar">
        <button
          type="button"
          class="btn btn-secondary btn-page"
          :disabled="currentPage <= 1 || loadingLogs"
          @click="goToPage(currentPage - 1)"
        >
          Anterior
        </button>
        <span class="pagination-status">
          Página {{ currentPage }} de {{ totalPages }}
        </span>
        <button
          type="button"
          class="btn btn-secondary btn-page"
          :disabled="currentPage >= totalPages || loadingLogs"
          @click="goToPage(currentPage + 1)"
        >
          Siguiente
        </button>
      </div>
    </section>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import vulnService from '@/application/services/vulnService'
import wazuhService from '@/application/services/wazuhService'

const PAGE_SIZE = 10

const connections = ref([])
const selectedConnection = ref('')
const filterConnectionId = ref('')
const logs = ref([])
const latestLog = ref(null)
const totalLogs = ref(0)
const currentPage = ref(1)
const loadingLogs = ref(false)
const syncing = ref(false)
const syncingMode = ref('') // 'one' | 'all' | ''
const error = ref('')
const successMessage = ref('')
const nowTick = ref(Date.now())

let tickInterval = null

const totalPages = computed(() => Math.max(1, Math.ceil(totalLogs.value / PAGE_SIZE)))

const formatExactDate = (dateString) => {
  if (!dateString) return 'N/A'
  const date = new Date(dateString)
  if (Number.isNaN(date.getTime())) return 'N/A'
  return date.toLocaleString('es-ES', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

const formatRelativeTime = (dateString) => {
  if (!dateString) return 'N/A'
  const date = new Date(dateString)
  if (Number.isNaN(date.getTime())) return 'N/A'

  const diffSeconds = Math.max(0, Math.floor((nowTick.value - date.getTime()) / 1000))
  if (diffSeconds < 60) return 'Hace menos de 1 minuto'

  const diffMinutes = Math.floor(diffSeconds / 60)
  if (diffMinutes < 60) {
    return diffMinutes === 1 ? 'Hace 1 minuto' : `Hace ${diffMinutes} minutos`
  }

  const diffHours = Math.floor(diffMinutes / 60)
  if (diffHours < 24) {
    return diffHours === 1 ? 'Hace 1 hora' : `Hace ${diffHours} horas`
  }

  const diffDays = Math.floor(diffHours / 24)
  return diffDays === 1 ? 'Hace 1 día' : `Hace ${diffDays} días`
}

const fetchConnections = async () => {
  try {
    const res = await wazuhService.getConnections()
    connections.value = res?.data || []
    if (!selectedConnection.value && connections.value.length > 0) {
      const firstActive = connections.value.find(c => c.is_active)
      if (firstActive) {
        selectedConnection.value = firstActive.id
      }
    }
  } catch {
    connections.value = []
  }
}

const fetchSyncLogs = async (page = 1) => {
  loadingLogs.value = true
  try {
    const params = { page, pageSize: PAGE_SIZE }
    if (filterConnectionId.value) {
      params.connectionId = filterConnectionId.value
    }
    const res = await vulnService.getSyncLogs(params)
    const data = res?.data || {}
    logs.value = Array.isArray(data.items) ? data.items : []
    latestLog.value = data.latest || null
    totalLogs.value = data.total ?? logs.value.length
    currentPage.value = data.page ?? page
    nowTick.value = Date.now()
  } catch (err) {
    error.value = err.response?.data?.detail || 'No se pudo cargar el historial de sincronizaciones.'
  } finally {
    loadingLogs.value = false
  }
}

const syncSelectedConnection = async () => {
  if (!selectedConnection.value) {
    error.value = 'Selecciona una conexión antes de sincronizar.'
    return
  }
  syncing.value = true
  syncingMode.value = 'one'
  error.value = ''
  successMessage.value = ''
  try {
    const res = await vulnService.syncVulns(selectedConnection.value)
    const count = res?.data?.synced ?? 0
    const connName = res?.data?.connection || 'la conexión seleccionada'
    successMessage.value = `Sincronización completada en ${connName}: ${count} vulnerabilidades procesadas.`
  } catch (err) {
    error.value = err.response?.data?.detail || 'Error durante la sincronización con Wazuh.'
  } finally {
    syncing.value = false
    syncingMode.value = ''
    await fetchSyncLogs(1)
  }
}

const syncAllConnections = async () => {
  syncing.value = true
  syncingMode.value = 'all'
  error.value = ''
  successMessage.value = ''
  try {
    const res = await vulnService.syncAllVulns()
    const results = Array.isArray(res?.data) ? res.data : []
    const okCount = results.filter(r => r.ok).length
    const failCount = results.length - okCount
    if (failCount === 0) {
      successMessage.value = `Sincronización masiva completada (${okCount} conexión(es) actualizadas).`
    } else {
      error.value = `Sincronización masiva finalizada con advertencias: ${okCount} exitosa(s), ${failCount} con error.`
    }
  } catch (err) {
    error.value = err.response?.data?.detail || 'Error durante la sincronización masiva.'
  } finally {
    syncing.value = false
    syncingMode.value = ''
    await fetchSyncLogs(1)
  }
}

const onFilterChange = async () => {
  error.value = ''
  await fetchSyncLogs(1)
}

const goToPage = async (page) => {
  if (page < 1 || page > totalPages.value) return
  error.value = ''
  await fetchSyncLogs(page)
}

onMounted(async () => {
  await Promise.all([fetchConnections(), fetchSyncLogs(1)])
  tickInterval = setInterval(() => {
    nowTick.value = Date.now()
  }, 30000)
})

onUnmounted(() => {
  if (tickInterval) {
    clearInterval(tickInterval)
  }
})
</script>

<style scoped>
.sync-page {
  display: flex;
  flex-direction: column;
  gap: 1.5rem;
}

.section-header,
.history-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  flex-wrap: wrap;
  margin-bottom: 1.25rem;
}

.section-title {
  font-size: 1.15rem;
  font-weight: 700;
  color: var(--text-main);
}

.section-subtitle {
  font-size: 0.9rem;
  color: var(--text-muted);
  margin-top: 0.25rem;
}

.sync-actions-bar {
  display: flex;
  align-items: flex-end;
  gap: 1rem;
  flex-wrap: wrap;
}

.selector-group {
  flex: 1 1 280px;
  max-width: 420px;
}

.buttons-group {
  display: flex;
  gap: 0.75rem;
  flex-wrap: wrap;
}

.btn-secondary {
  background-color: var(--bg-dark);
  color: var(--text-main);
  border: 1px solid var(--border);
}

.btn-secondary:hover:not(:disabled) {
  background-color: var(--bg-hover);
  border-color: var(--primary);
  color: var(--primary);
}

.btn-secondary:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.latest-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: 1.25rem;
}

.latest-metric {
  display: flex;
  flex-direction: column;
  gap: 0.3rem;
  padding: 1rem 1.25rem;
  border-radius: var(--radius-sm);
  background-color: var(--bg-dark);
  border: 1px solid var(--border);
}

.metric-label {
  font-size: 0.75rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--text-muted);
}

.metric-value {
  font-size: 1.1rem;
  font-weight: 700;
  color: var(--text-main);
}

.metric-value.highlight {
  color: var(--primary);
}

.metric-sub {
  font-size: 0.85rem;
  color: var(--text-muted);
}

.empty-latest,
.empty-state {
  padding: 1.5rem;
  text-align: center;
  color: var(--text-muted);
  background-color: var(--bg-dark);
  border-radius: var(--radius-sm);
  border: 1px dashed var(--border);
}

.history-controls {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  flex-wrap: wrap;
}

.filter-select {
  width: auto;
  min-width: 220px;
  padding: 0.55rem 0.85rem;
}

.cell-primary {
  font-weight: 600;
  color: var(--text-main);
}

.cell-secondary {
  font-size: 0.8rem;
  color: var(--text-muted);
}

.badge-success {
  background-color: var(--success-bg);
  color: var(--success);
  border: 1px solid rgba(5, 150, 105, 0.3);
}

.badge-error {
  background-color: var(--danger-bg);
  color: var(--danger);
  border: 1px solid rgba(220, 38, 38, 0.3);
}

.alert {
  padding: 0.9rem 1.25rem;
  border-radius: var(--radius-sm);
  font-size: 0.92rem;
  font-weight: 500;
}

.alert-danger {
  background-color: var(--danger-bg);
  color: var(--danger);
  border: 1px solid rgba(220, 38, 38, 0.3);
}

.alert-success {
  background-color: var(--success-bg);
  color: var(--success);
  border: 1px solid rgba(5, 150, 105, 0.3);
}

.pagination-bar {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 1rem;
  margin-top: 1.25rem;
}

.pagination-status {
  font-size: 0.9rem;
  color: var(--text-muted);
  font-weight: 500;
}

.table-wrapper.is-loading {
  opacity: 0.6;
  transition: opacity 0.15s ease;
}
</style>
