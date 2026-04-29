<template>
  <div class="server-dashboard" v-if="serverStats">
    <div class="dashboard-header">
      <h3>服务器状态</h3>
      <div class="refresh-buttons">
        <button class="btn-refresh" @click="refreshStats" :disabled="refreshing">
          <span v-if="refreshing" class="loading-small"></span>
          <span v-else>刷新</span>
        </button>
      </div>
    </div>

    <div class="dashboard-section">
      <h4 class="section-title">
        <span class="icon">💻</span>
        系统信息
      </h4>
      <div class="info-grid">
        <div class="info-item">
          <span class="info-label">主机名</span>
          <span class="info-value">{{ stats.system?.hostname || 'N/A' }}</span>
        </div>
        <div class="info-item">
          <span class="info-label">操作系统</span>
          <span class="info-value">{{ stats.system?.os || 'N/A' }}</span>
        </div>
        <div class="info-item">
          <span class="info-label">内核版本</span>
          <span class="info-value">{{ stats.system?.kernel || 'N/A' }}</span>
        </div>
        <div class="info-item">
          <span class="info-label">运行时间</span>
          <span class="info-value">{{ formatUptime(stats.system?.uptime) }}</span>
        </div>
      </div>
    </div>

    <div class="dashboard-section">
      <h4 class="section-title">
        <span class="icon">⚡</span>
        系统负载
      </h4>
      <div class="load-container">
        <div class="load-item">
          <span class="load-label">1分钟</span>
          <span class="load-value" :class="getLoadColor(stats.load?.load_1m)">
            {{ stats.load?.load_1m?.toFixed(2) || '0.00' }}
          </span>
        </div>
        <div class="load-item">
          <span class="load-label">5分钟</span>
          <span class="load-value" :class="getLoadColor(stats.load?.load_5m)">
            {{ stats.load?.load_5m?.toFixed(2) || '0.00' }}
          </span>
        </div>
        <div class="load-item">
          <span class="load-label">15分钟</span>
          <span class="load-value" :class="getLoadColor(stats.load?.load_15m)">
            {{ stats.load?.load_15m?.toFixed(2) || '0.00' }}
          </span>
        </div>
      </div>
      <div class="process-info">
        <span>运行进程: <strong>{{ stats.load?.running_processes || 0 }}</strong> / {{ stats.processes?.total_processes || 0 }}</span>
      </div>
    </div>

    <div class="dashboard-section">
      <h4 class="section-title">
        <span class="icon">🔧</span>
        CPU 与内存
      </h4>
      <div class="resource-container">
        <div class="resource-item">
          <div class="resource-header">
            <span class="resource-label">CPU 使用率</span>
            <span class="resource-value">{{ stats.cpu_memory?.cpu_usage || 0 }}%</span>
          </div>
          <div class="progress-bar">
            <div class="progress-fill" 
                 :style="{ width: (stats.cpu_memory?.cpu_usage || 0) + '%' }"
                 :class="getCpuColor(stats.cpu_memory?.cpu_usage)">
            </div>
          </div>
          <div class="resource-detail">
            核心数: {{ stats.cpu_memory?.cpu_cores || 1 }}
          </div>
        </div>

        <div class="resource-item">
          <div class="resource-header">
            <span class="resource-label">内存使用</span>
            <span class="resource-value">{{ stats.cpu_memory?.memory_percent || 0 }}%</span>
          </div>
          <div class="progress-bar">
            <div class="progress-fill" 
                 :style="{ width: (stats.cpu_memory?.memory_percent || 0) + '%' }"
                 :class="getMemoryColor(stats.cpu_memory?.memory_percent)">
            </div>
          </div>
          <div class="resource-detail">
            已用: {{ formatMB(stats.cpu_memory?.memory_used) }} / 总计: {{ formatMB(stats.cpu_memory?.memory_total) }}
          </div>
        </div>

        <div class="resource-item" v-if="stats.cpu_memory?.swap_total > 0">
          <div class="resource-header">
            <span class="resource-label">Swap 使用</span>
            <span class="resource-value">{{ stats.cpu_memory?.swap_percent || 0 }}%</span>
          </div>
          <div class="progress-bar">
            <div class="progress-fill" 
                 :style="{ width: (stats.cpu_memory?.swap_percent || 0) + '%' }"
                 :class="getSwapColor(stats.cpu_memory?.swap_percent)">
            </div>
          </div>
          <div class="resource-detail">
            已用: {{ formatMB(stats.cpu_memory?.swap_used) }} / 总计: {{ formatMB(stats.cpu_memory?.swap_total) }}
          </div>
        </div>
      </div>
    </div>

    <div class="dashboard-section">
      <h4 class="section-title">
        <span class="icon">🌐</span>
        网络状态
      </h4>
      <div class="network-summary">
        <div class="network-item">
          <span class="network-label">⬇ 接收</span>
          <span class="network-value">{{ formatBytes(stats.network?.total_rx_bytes) }}</span>
        </div>
        <div class="network-item">
          <span class="network-label">⬆ 发送</span>
          <span class="network-value">{{ formatBytes(stats.network?.total_tx_bytes) }}</span>
        </div>
      </div>
      <div class="interface-list" v-if="stats.network?.interfaces?.length">
        <div class="interface-item" v-for="iface in stats.network.interfaces" :key="iface.name">
          <span class="iface-name">{{ iface.name }}</span>
          <div class="iface-stats">
            <span>RX: {{ formatBytes(iface.rx_bytes) }}</span>
            <span>TX: {{ formatBytes(iface.tx_bytes) }}</span>
          </div>
        </div>
      </div>
    </div>

    <div class="dashboard-section">
      <h4 class="section-title">
        <span class="icon">💾</span>
        磁盘使用
      </h4>
      <div class="disk-list" v-if="stats.disk?.disks?.length">
        <div class="disk-item" v-for="disk in stats.disk.disks" :key="disk.mounted">
          <div class="disk-header">
            <span class="disk-mount">{{ disk.mounted }}</span>
            <span class="disk-percent">{{ disk.use_percent }}</span>
          </div>
          <div class="progress-bar">
            <div class="progress-fill" 
                 :style="{ width: disk.use_percent }"
                 :class="getDiskColor(disk.use_percent)">
            </div>
          </div>
          <div class="disk-detail">
            <span>已用: {{ disk.used }}</span>
            <span>总计: {{ disk.size }}</span>
            <span>可用: {{ disk.available }}</span>
          </div>
        </div>
      </div>
      <div v-else class="no-data">暂无磁盘信息</div>
    </div>

    <div class="dashboard-section">
      <h4 class="section-title">
        <span class="icon">📊</span>
        进程资源占用 (Top 10)
      </h4>
      <div class="process-table" v-if="stats.processes?.processes?.length">
        <div class="table-header">
          <span class="col-pid">PID</span>
          <span class="col-user">用户</span>
          <span class="col-cpu">CPU%</span>
          <span class="col-mem">MEM%</span>
          <span class="col-cmd">命令</span>
        </div>
        <div class="table-body">
          <div class="table-row" v-for="proc in topProcesses" :key="proc.pid">
            <span class="col-pid">{{ proc.pid }}</span>
            <span class="col-user">{{ proc.user }}</span>
            <span class="col-cpu" :class="getCpuColor(proc.cpu)">{{ proc.cpu?.toFixed(1) }}%</span>
            <span class="col-mem" :class="getMemoryColor(proc.memory)">{{ proc.memory?.toFixed(1) }}%</span>
            <span class="col-cmd" :title="proc.command">{{ truncateCommand(proc.command) }}</span>
          </div>
        </div>
      </div>
      <div v-else class="no-data">暂无进程信息</div>
    </div>
  </div>

  <div class="dashboard-placeholder" v-else>
    <div class="placeholder-content">
      <span class="placeholder-icon">🖥️</span>
      <p>连接服务器后显示系统状态</p>
    </div>
  </div>
</template>

<script>
export default {
  name: 'ServerDashboard',
  props: {
    serverStats: {
      type: Object,
      default: null
    },
    refreshStats: {
      type: Function,
      default: null
    },
    refreshing: {
      type: Boolean,
      default: false
    }
  },
  computed: {
    stats() {
      return this.serverStats || {}
    },
    topProcesses() {
      const processes = this.stats.processes?.processes || []
      return processes.slice(0, 10)
    }
  },
  methods: {
    formatMB(bytes) {
      if (!bytes) return '0 MB'
      if (bytes < 1024) {
        return `${bytes} MB`
      }
      const gb = (bytes / 1024).toFixed(1)
      return `${gb} GB`
    },
    formatBytes(bytes) {
      if (!bytes) return '0 B'
      const units = ['B', 'KB', 'MB', 'GB', 'TB']
      let size = bytes
      let unitIndex = 0
      while (size >= 1024 && unitIndex < units.length - 1) {
        size /= 1024
        unitIndex++
      }
      return `${size.toFixed(2)} ${units[unitIndex]}`
    },
    formatUptime(uptime) {
      if (!uptime) return 'N/A'
      return uptime.replace('up ', '').trim()
    },
    getLoadColor(load) {
      if (!load) return ''
      if (load > 10) return 'load-high'
      if (load > 5) return 'load-medium'
      return 'load-low'
    },
    getCpuColor(percent) {
      if (!percent) return ''
      if (percent > 80) return 'cpu-high'
      if (percent > 50) return 'cpu-medium'
      return 'cpu-low'
    },
    getMemoryColor(percent) {
      if (!percent) return ''
      if (percent > 80) return 'mem-high'
      if (percent > 50) return 'mem-medium'
      return 'mem-low'
    },
    getSwapColor(percent) {
      if (!percent) return ''
      if (percent > 50) return 'swap-high'
      if (percent > 0) return 'swap-medium'
      return 'swap-low'
    },
    getDiskColor(percentStr) {
      if (!percentStr) return ''
      const percent = parseInt(percentStr)
      if (percent > 80) return 'disk-high'
      if (percent > 50) return 'disk-medium'
      return 'disk-low'
    },
    truncateCommand(command) {
      if (!command) return ''
      if (command.length > 30) {
        return command.substring(0, 30) + '...'
      }
      return command
    }
  }
}
</script>

<style scoped>
.server-dashboard {
  background: linear-gradient(180deg, #1a1a2e 0%, #16213e 100%);
  height: 100%;
  overflow-y: auto;
  padding: 15px;
  border-left: 1px solid #0f3460;
}

.dashboard-placeholder {
  background: linear-gradient(180deg, #1a1a2e 0%, #16213e 100%);
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  border-left: 1px solid #0f3460;
}

.placeholder-content {
  text-align: center;
  color: #666;
}

.placeholder-icon {
  font-size: 48px;
  display: block;
  margin-bottom: 15px;
  opacity: 0.5;
}

.dashboard-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
  padding-bottom: 10px;
  border-bottom: 1px solid #0f3460;
}

.dashboard-header h3 {
  margin: 0;
  color: #e94560;
  font-size: 18px;
}

.btn-refresh {
  background: #0f3460;
  color: #fff;
  border: none;
  padding: 6px 12px;
  border-radius: 4px;
  cursor: pointer;
  font-size: 12px;
  display: flex;
  align-items: center;
  gap: 6px;
}

.btn-refresh:hover:not(:disabled) {
  background: #1a4a80;
}

.btn-refresh:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.loading-small {
  display: inline-block;
  width: 12px;
  height: 12px;
  border: 2px solid rgba(255, 255, 255, 0.3);
  border-radius: 50%;
  border-top-color: #fff;
  animation: spin 1s ease-in-out infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

.dashboard-section {
  margin-bottom: 20px;
}

.section-title {
  color: #4ec9b0;
  font-size: 14px;
  margin: 0 0 12px 0;
  display: flex;
  align-items: center;
  gap: 8px;
}

.icon {
  font-size: 16px;
}

.info-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
}

.info-item {
  background: rgba(15, 52, 96, 0.5);
  padding: 10px;
  border-radius: 6px;
}

.info-label {
  display: block;
  font-size: 11px;
  color: #888;
  margin-bottom: 4px;
}

.info-value {
  display: block;
  font-size: 13px;
  color: #ddd;
  font-weight: 500;
}

.load-container {
  display: flex;
  gap: 15px;
  margin-bottom: 10px;
}

.load-item {
  flex: 1;
  text-align: center;
  background: rgba(15, 52, 96, 0.5);
  padding: 12px;
  border-radius: 6px;
}

.load-label {
  display: block;
  font-size: 11px;
  color: #888;
  margin-bottom: 6px;
}

.load-value {
  display: block;
  font-size: 20px;
  font-weight: bold;
  color: #4ec9b0;
}

.load-value.load-low { color: #28a745; }
.load-value.load-medium { color: #ffc107; }
.load-value.load-high { color: #dc3545; }

.process-info {
  text-align: center;
  font-size: 12px;
  color: #888;
}

.process-info strong {
  color: #e94560;
}

.resource-container {
  display: flex;
  flex-direction: column;
  gap: 15px;
}

.resource-item {
  background: rgba(15, 52, 96, 0.5);
  padding: 12px;
  border-radius: 6px;
}

.resource-header {
  display: flex;
  justify-content: space-between;
  margin-bottom: 8px;
}

.resource-label {
  font-size: 12px;
  color: #aaa;
}

.resource-value {
  font-size: 14px;
  font-weight: bold;
  color: #4ec9b0;
}

.progress-bar {
  height: 12px;
  background: #0f3460;
  border-radius: 6px;
  overflow: hidden;
}

.progress-fill {
  height: 100%;
  transition: width 0.3s ease;
  border-radius: 6px;
}

.progress-fill.cpu-low,
.progress-fill.mem-low,
.progress-fill.disk-low {
  background: linear-gradient(90deg, #28a745, #34ce57);
}

.progress-fill.cpu-medium,
.progress-fill.mem-medium,
.progress-fill.disk-medium {
  background: linear-gradient(90deg, #ffc107, #ffda6a);
}

.progress-fill.cpu-high,
.progress-fill.mem-high,
.progress-fill.disk-high,
.progress-fill.swap-medium,
.progress-fill.swap-high {
  background: linear-gradient(90deg, #dc3545, #f1737e);
}

.resource-detail {
  margin-top: 6px;
  font-size: 11px;
  color: #666;
}

.network-summary {
  display: flex;
  gap: 15px;
  margin-bottom: 10px;
}

.network-item {
  flex: 1;
  text-align: center;
  background: rgba(15, 52, 96, 0.5);
  padding: 12px;
  border-radius: 6px;
}

.network-label {
  display: block;
  font-size: 11px;
  color: #888;
  margin-bottom: 6px;
}

.network-value {
  display: block;
  font-size: 14px;
  font-weight: bold;
  color: #4ec9b0;
}

.interface-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.interface-item {
  background: rgba(15, 52, 96, 0.3);
  padding: 8px 10px;
  border-radius: 4px;
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.iface-name {
  font-size: 12px;
  color: #aaa;
  font-weight: 500;
}

.iface-stats {
  display: flex;
  gap: 15px;
  font-size: 11px;
  color: #666;
}

.disk-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.disk-item {
  background: rgba(15, 52, 96, 0.5);
  padding: 12px;
  border-radius: 6px;
}

.disk-header {
  display: flex;
  justify-content: space-between;
  margin-bottom: 8px;
}

.disk-mount {
  font-size: 12px;
  color: #aaa;
}

.disk-percent {
  font-size: 14px;
  font-weight: bold;
  color: #4ec9b0;
}

.disk-detail {
  margin-top: 6px;
  display: flex;
  justify-content: space-between;
  font-size: 11px;
  color: #666;
}

.process-table {
  background: rgba(15, 52, 96, 0.3);
  border-radius: 6px;
  overflow: hidden;
}

.table-header {
  display: grid;
  grid-template-columns: 50px 60px 50px 50px 1fr;
  padding: 8px 10px;
  background: rgba(15, 52, 96, 0.5);
  font-size: 11px;
  color: #888;
  font-weight: 600;
}

.table-body {
  max-height: 300px;
  overflow-y: auto;
}

.table-row {
  display: grid;
  grid-template-columns: 50px 60px 50px 50px 1fr;
  padding: 8px 10px;
  border-bottom: 1px solid rgba(15, 52, 96, 0.3);
  font-size: 11px;
}

.table-row:last-child {
  border-bottom: none;
}

.table-row:hover {
  background: rgba(15, 52, 96, 0.2);
}

.col-pid, .col-user, .col-cpu, .col-mem {
  color: #aaa;
}

.col-cpu.cpu-low, .col-mem.mem-low { color: #28a745; }
.col-cpu.cpu-medium, .col-mem.mem-medium { color: #ffc107; }
.col-cpu.cpu-high, .col-mem.mem-high { color: #dc3545; }

.col-cmd {
  color: #ddd;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.no-data {
  text-align: center;
  padding: 20px;
  color: #666;
  font-size: 12px;
}

.server-dashboard::-webkit-scrollbar {
  width: 6px;
}

.server-dashboard::-webkit-scrollbar-track {
  background: #0f3460;
}

.server-dashboard::-webkit-scrollbar-thumb {
  background: #e94560;
  border-radius: 3px;
}

.table-body::-webkit-scrollbar {
  width: 4px;
}

.table-body::-webkit-scrollbar-track {
  background: #0f3460;
}

.table-body::-webkit-scrollbar-thumb {
  background: #e94560;
  border-radius: 2px;
}
</style>
