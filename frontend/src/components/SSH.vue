<template>
  <div class="ssh-container">
    <div class="ssh-header">
      <div class="header-left">
        <h2>SSH 终端</h2>
      </div>
      <div class="header-right">
        <span class="username">欢迎, {{ username }}</span>
        <button class="btn btn-secondary small" @click="goToKeys">密钥管理</button>
        <button class="btn btn-danger small" @click="logout">退出登录</button>
      </div>
    </div>

    <div class="ssh-content">
      <div v-if="!connected" class="connect-panel">
        <div class="connection-form">
          <h3>连接 SSH</h3>
          
          <div v-if="savedKeys.length > 0" class="saved-keys">
            <label>选择已保存的密钥</label>
            <select v-model="selectedKey" @change="loadKey">
              <option value="">-- 选择密钥 --</option>
              <option v-for="key in savedKeys" :key="key.id" :value="key.id">
                {{ key.name }} ({{ key.host }})
              </option>
            </select>
          </div>
          
          <div class="divider" v-if="savedKeys.length > 0">
            <span>或手动连接</span>
          </div>
          
          <div class="form-group">
            <label>主机地址</label>
            <input 
              type="text" 
              v-model="connection.host" 
              placeholder="例如: 192.168.1.100"
            />
          </div>
          
          <div class="form-group">
            <label>端口</label>
            <input 
              type="number" 
              v-model="connection.port" 
              placeholder="22"
            />
          </div>
          
          <div class="form-group">
            <label>用户名</label>
            <input 
              type="text" 
              v-model="connection.username" 
              placeholder="root"
            />
          </div>
          
          <div class="form-group">
            <label>认证方式</label>
            <select v-model="connection.authType">
              <option value="password">密码认证</option>
              <option value="key">密钥认证</option>
            </select>
          </div>
          
          <div v-if="connection.authType === 'password'" class="form-group">
            <label>密码</label>
            <input 
              type="password" 
              v-model="connection.password" 
              placeholder="输入密码"
            />
          </div>
          
          <div v-if="connection.authType === 'key'" class="form-group">
            <label>私钥</label>
            <textarea 
              v-model="connection.privateKey" 
              placeholder="粘贴私钥内容"
            ></textarea>
          </div>
          
          <div v-if="connection.authType === 'key'" class="form-group">
            <label>密钥密码 (可选)</label>
            <input 
              type="password" 
              v-model="connection.passphrase" 
              placeholder="如果密钥有密码"
            />
          </div>
          
          <div class="form-group checkbox-group">
            <label>
              <input type="checkbox" v-model="saveKeyChecked" />
              保存密钥
            </label>
          </div>
          
          <div v-if="saveKeyChecked" class="save-key-form">
            <div class="form-group">
              <label>密钥名称</label>
              <input 
                type="text" 
                v-model="connection.keyName" 
                placeholder="例如: 我的服务器"
              />
            </div>
          </div>
          
          <button 
            class="btn btn-success" 
            @click="handleConnect" 
            :disabled="connecting"
          >
            <span v-if="connecting" class="loading"></span>
            <span v-else>连接</span>
          </button>
          
          <div v-if="connectError" class="error-message">{{ connectError }}</div>
        </div>
      </div>

      <div v-if="connected" class="main-content">
        <div class="tabs-header">
          <div 
            class="tab-item" 
            :class="{ active: activeTab === 'terminal' }"
            @click="switchTab('terminal')"
          >
            <span class="tab-icon">💻</span>
            <span class="tab-name">终端</span>
          </div>
          <div 
            class="tab-item" 
            :class="{ active: activeTab === 'files' }"
            @click="switchTab('files')"
          >
            <span class="tab-icon">📁</span>
            <span class="tab-name">文件管理器</span>
          </div>
          <div 
            class="tab-item" 
            :class="{ active: activeTab === 'dashboard' }"
            @click="switchTab('dashboard')"
          >
            <span class="tab-icon">📊</span>
            <span class="tab-name">系统监控</span>
          </div>
          <div class="tab-spacer"></div>
          <div class="connection-badge">
            <span class="connection-dot"></span>
            <span class="connection-text">{{ connection.username }}@{{ connection.host }}</span>
          </div>
          <button class="btn btn-danger small" @click="handleDisconnect">断开连接</button>
        </div>

        <div class="tabs-content">
          <div v-if="activeTab === 'terminal'" class="tab-panel terminal-panel">
            <div class="terminal-section">
              <div class="terminal-header">
                <span class="connection-info">
                  {{ connection.username }}@{{ connection.host }}:{{ connection.port }}
                </span>
              </div>
              <div ref="terminalWrapper" class="terminal-wrapper">
                <div ref="terminalRef" class="terminal"></div>
              </div>
            </div>
          </div>

          <div v-else-if="activeTab === 'files'" class="tab-panel files-panel">
            <FileManager 
              :socket="socket" 
              :connected="connected"
            />
          </div>

          <div v-else-if="activeTab === 'dashboard'" class="tab-panel dashboard-panel">
            <ServerDashboard 
              :serverStats="serverStats" 
              :refreshStats="refreshServerStats"
              :refreshing="refreshingStats"
            />
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import { Terminal } from 'xterm'
import { FitAddon } from 'xterm-addon-fit'
import { io } from 'socket.io-client'
import axios from 'axios'
import ServerDashboard from './ServerDashboard.vue'
import FileManager from './FileManager.vue'

const API_BASE = '/api'

export default {
  name: 'SSH',
  components: {
    ServerDashboard,
    FileManager
  },
  data() {
    return {
      username: localStorage.getItem('username') || '',
      connected: false,
      connecting: false,
      connectError: '',
      selectedKey: '',
      savedKeys: [],
      saveKeyChecked: true,
      activeTab: 'terminal',
      connection: {
        host: '',
        port: 22,
        username: '',
        authType: 'password',
        password: '',
        privateKey: '',
        passphrase: '',
        keyName: ''
      },
      socket: null,
      terminal: null,
      fitAddon: null,
      token: localStorage.getItem('token'),
      serverStats: null,
      statsRefreshInterval: null,
      isSidebarOpen: true,
      refreshingStats: false
    }
  },
  mounted() {
    this.loadSavedKeys()
    window.addEventListener('resize', this.handleResize)
  },
  beforeUnmount() {
    window.removeEventListener('resize', this.handleResize)
    this.cleanup()
  },
  methods: {
    cleanup() {
      if (this.statsRefreshInterval) {
        clearInterval(this.statsRefreshInterval)
        this.statsRefreshInterval = null
      }
      this.serverStats = null
      
      if (this.socket) {
        try {
          this.socket.emit('ssh_disconnect')
          this.socket.disconnect()
        } catch (e) {
          console.error('Socket cleanup error:', e)
        }
        this.socket = null
      }
      
      if (this.terminal) {
        try {
          this.terminal.dispose()
        } catch (e) {
          console.error('Terminal dispose error:', e)
        }
        this.terminal = null
      }
      
      this.fitAddon = null
    },
    switchTab(tab) {
      this.activeTab = tab
      if (tab === 'terminal') {
        this.$nextTick(() => {
          this.handleResize()
        })
      }
    },
    toggleSidebar() {
      this.isSidebarOpen = !this.isSidebarOpen
      this.$nextTick(() => {
        this.handleResize()
      })
    },
    refreshServerStats() {
      if (this.socket && this.connected) {
        this.refreshingStats = true
        this.socket.emit('get_server_stats')
      }
    },
    startStatsRefresh() {
      this.refreshServerStats()
      
      this.statsRefreshInterval = setInterval(() => {
        if (this.socket && this.connected) {
          this.socket.emit('get_server_stats')
        }
      }, 5000)
    },
    stopStatsRefresh() {
      if (this.statsRefreshInterval) {
        clearInterval(this.statsRefreshInterval)
        this.statsRefreshInterval = null
      }
    },
    async loadSavedKeys() {
      if (!this.token) {
        console.warn('No token found, skipping key load')
        return
      }
      
      try {
        const response = await axios.get(`${API_BASE}/ssh-keys`, {
          headers: { Authorization: `Bearer ${this.token}` }
        })
        this.savedKeys = response.data
      } catch (error) {
        console.error('加载密钥失败:', error.response || error)
        if (error.response && error.response.status === 422) {
          console.error('Token validation failed. Please login again.')
        }
      }
    },
    async loadKey() {
      if (!this.selectedKey) return
      
      if (!this.token) {
        this.connectError = '请先登录'
        return
      }
      
      try {
        const response = await axios.post(`${API_BASE}/ssh-keys/${this.selectedKey}/connect`, {}, {
          headers: { Authorization: `Bearer ${this.token}` }
        })
        
        const data = response.data
        this.connection = {
          ...this.connection,
          host: data.host,
          port: data.port,
          username: data.username,
          authType: data.auth_type,
          password: data.password || '',
          privateKey: data.private_key || '',
          passphrase: data.passphrase || ''
        }
      } catch (error) {
        console.error('加载密钥失败:', error)
        this.connectError = '加载密钥失败: ' + (error.response?.data?.msg || error.message)
      }
    },
    async handleConnect() {
      if (!this.connection.host || !this.connection.username) {
        this.connectError = '请填写主机地址和用户名'
        return
      }
      
      if (this.saveKeyChecked && !this.connection.keyName) {
        this.connectError = '请输入密钥名称'
        return
      }
      
      this.connecting = true
      this.connectError = ''
      
      try {
        if (this.saveKeyChecked && this.token) {
          await this.saveKey()
        }
        
        this.initSocket()
        
        const connectData = {
          host: this.connection.host,
          port: parseInt(this.connection.port) || 22,
          username: this.connection.username
        }
        
        if (this.connection.authType === 'password') {
          connectData.password = this.connection.password
        } else {
          connectData.private_key = this.connection.privateKey
          connectData.passphrase = this.connection.passphrase
        }
        
        this.socket.emit('ssh_connect', connectData)
      } catch (error) {
        this.connectError = error.message || '连接失败'
        this.connecting = false
      }
    },
    async saveKey() {
      const keyData = {
        name: this.connection.keyName,
        host: this.connection.host,
        port: parseInt(this.connection.port) || 22,
        username: this.connection.username,
        auth_type: this.connection.authType
      }
      
      if (this.connection.authType === 'password') {
        keyData.password = this.connection.password
      } else {
        keyData.private_key = this.connection.privateKey
        keyData.passphrase = this.connection.passphrase
      }
      
      await axios.post(`${API_BASE}/ssh-keys`, keyData, {
        headers: { Authorization: `Bearer ${this.token}` }
      })
      
      await this.loadSavedKeys()
    },
    initSocket() {
      if (this.socket) {
        try {
          this.socket.disconnect()
        } catch (e) {}
      }
      
      this.socket = io({
        transports: ['polling', 'websocket'],
        autoConnect: true,
        reconnection: true
      })
      
      this.socket.on('connect', () => {
        console.log('Socket connected, authenticating...')
        if (this.token) {
          this.socket.emit('authenticate', { token: this.token })
        }
      })
      
      this.socket.on('disconnect', () => {
        console.log('Socket disconnected')
      })
      
      this.socket.on('connect_error', (error) => {
        console.error('Socket connect error:', error)
        this.connectError = 'Socket连接错误: ' + error.message
        this.connecting = false
      })
      
      this.socket.on('auth_success', () => {
        console.log('Socket auth success')
      })
      
      this.socket.on('auth_error', (data) => {
        console.error('Socket auth error:', data)
        this.connectError = data.msg || '认证失败'
        this.connecting = false
      })
      
      this.socket.on('ssh_connected', () => {
        console.log('SSH connected')
        this.connecting = false
        this.connected = true
        this.serverStats = {}
        this.$nextTick(() => {
          this.initTerminal()
          this.startStatsRefresh()
        })
      })
      
      this.socket.on('ssh_error', (data) => {
        console.error('SSH error:', data)
        this.connectError = data.msg || 'SSH连接失败'
        this.connecting = false
        this.connected = false
      })
      
      this.socket.on('ssh_output', (data) => {
        if (this.terminal && data.data) {
          try {
            this.terminal.write(data.data)
          } catch (e) {
            console.error('Terminal write error:', e)
          }
        }
      })
      
      this.socket.on('ssh_disconnected', () => {
        console.log('SSH disconnected')
        this.connected = false
        this.connecting = false
        this.stopStatsRefresh()
      })
      
      this.socket.on('server_stats', (data) => {
        this.serverStats = data
        this.refreshingStats = false
      })
      
      this.socket.on('server_stats_error', (data) => {
        console.error('Server stats error:', data)
        this.refreshingStats = false
      })
    },
    initTerminal() {
      const terminalRef = this.$refs.terminalRef
      
      if (!terminalRef) {
        console.error('Terminal ref not found')
        return
      }
      
      if (this.terminal) {
        try {
          this.terminal.dispose()
        } catch (e) {}
      }
      
      this.terminal = new Terminal({
        cols: 120,
        rows: 40,
        cursorBlink: true,
        theme: {
          background: '#1e1e1e',
          foreground: '#d4d4d4'
        },
        allowProposedApi: true
      })
      
      this.fitAddon = new FitAddon()
      this.terminal.loadAddon(this.fitAddon)
      
      this.terminal.open(terminalRef)
      
      this.terminal.onData((data) => {
        if (this.socket && this.connected) {
          this.socket.emit('ssh_input', { data })
        }
      })
      
      this.terminal.onResize((size) => {
        if (this.socket) {
          this.socket.emit('ssh_resize', {
            width: size.cols,
            height: size.rows
          })
        }
      })
      
      this.handleResize()
    },
    handleResize() {
      if (this.fitAddon && this.connected) {
        try {
          this.fitAddon.fit()
        } catch (e) {
          console.error('Fit addon error:', e)
        }
      }
    },
    handleDisconnect() {
      this.connected = false
      this.connecting = false
      this.stopStatsRefresh()
      
      if (this.socket) {
        try {
          this.socket.emit('ssh_disconnect')
        } catch (e) {}
      }
      
      if (this.terminal) {
        try {
          this.terminal.dispose()
        } catch (e) {}
        this.terminal = null
      }
      
      this.fitAddon = null
      this.serverStats = null
    },
    goToKeys() {
      this.$router.push('/keys')
    },
    logout() {
      this.cleanup()
      localStorage.removeItem('token')
      localStorage.removeItem('username')
      this.$router.push('/login')
    }
  }
}
</script>

<style scoped>
.ssh-container {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
}

.ssh-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 15px 30px;
  background: #16213e;
  border-bottom: 1px solid #0f3460;
}

.header-left h2 {
  color: #e94560;
  margin: 0;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 15px;
}

.username {
  color: #aaa;
  font-size: 14px;
}

.btn.small {
  width: auto;
  padding: 8px 16px;
  font-size: 14px;
}

.ssh-content {
  flex: 1;
  padding: 20px;
  overflow: auto;
}

.connect-panel {
  display: flex;
  justify-content: center;
  padding-top: 50px;
}

.connection-form {
  background: #16213e;
  padding: 30px;
  border-radius: 10px;
  width: 100%;
  max-width: 500px;
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.3);
}

.connection-form h3 {
  text-align: center;
  color: #e94560;
  margin-bottom: 25px;
}

.saved-keys {
  margin-bottom: 20px;
}

.saved-keys label {
  display: block;
  margin-bottom: 8px;
  color: #eee;
  font-size: 14px;
}

.saved-keys select {
  width: 100%;
  padding: 12px 15px;
  border: 1px solid #0f3460;
  border-radius: 5px;
  background: #0f3460;
  color: #fff;
  font-size: 14px;
}

.divider {
  text-align: center;
  margin: 20px 0;
  color: #666;
  position: relative;
}

.divider::before {
  content: '';
  position: absolute;
  top: 50%;
  left: 0;
  right: 0;
  height: 1px;
  background: #333;
  z-index: 1;
}

.divider span {
  background: #16213e;
  padding: 0 10px;
  position: relative;
  z-index: 2;
}

.checkbox-group label {
  display: flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;
  color: #eee;
  font-size: 14px;
}

.checkbox-group input {
  width: auto;
}

.save-key-form {
  background: #0f3460;
  padding: 15px;
  border-radius: 5px;
  margin-bottom: 20px;
}

.main-content {
  display: flex;
  flex-direction: column;
  height: calc(100vh - 140px);
  gap: 0;
  border-radius: 16px;
  overflow: hidden;
}

.tabs-header {
  display: flex;
  align-items: center;
  padding: 12px 16px;
  background: rgba(15, 52, 96, 0.6);
  border-bottom: 1px solid rgba(255, 255, 255, 0.1);
  gap: 8px;
}

.tab-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 20px;
  border-radius: 12px;
  cursor: pointer;
  transition: all 0.2s ease;
  color: rgba(255, 255, 255, 0.6);
}

.tab-item:hover {
  background: rgba(255, 255, 255, 0.05);
  color: rgba(255, 255, 255, 0.8);
}

.tab-item.active {
  background: linear-gradient(135deg, #e94560, #ff6b81);
  color: #fff;
  box-shadow: 0 4px 15px rgba(233, 69, 96, 0.3);
}

.tab-icon {
  font-size: 18px;
}

.tab-name {
  font-size: 14px;
  font-weight: 500;
}

.tab-spacer {
  flex: 1;
}

.connection-badge {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 16px;
  background: rgba(40, 167, 69, 0.2);
  border-radius: 20px;
  margin-right: 8px;
}

.connection-dot {
  width: 8px;
  height: 8px;
  background: #28a745;
  border-radius: 50%;
  animation: pulse 2s infinite;
}

@keyframes pulse {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.5; }
}

.connection-text {
  color: #28a745;
  font-size: 13px;
  font-family: monospace;
}

.tabs-content {
  flex: 1;
  display: flex;
  overflow: hidden;
}

.tab-panel {
  flex: 1;
  display: flex;
  overflow: hidden;
}

.terminal-panel {
  background: #1e1e1e;
}

.files-panel {
  background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
}

.dashboard-panel {
  background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
  padding: 20px;
  overflow-y: auto;
}

.terminal-section {
  flex: 1;
  background: #1e1e1e;
  border-radius: 0;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.terminal-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 10px 15px;
  background: #2d2d2d;
  border-bottom: 1px solid #3c3c3c;
}

.connection-info {
  color: #4ec9b0;
  font-family: monospace;
  font-size: 14px;
}

.terminal-wrapper {
  flex: 1;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.terminal {
  flex: 1;
  width: 100%;
  height: 100%;
  padding: 10px;
}

.dashboard-section {
  width: 100%;
  border-radius: 16px;
  overflow: hidden;
}

.slide-enter-active,
.slide-leave-active {
  transition: width 0.3s ease, opacity 0.3s ease;
}

.slide-enter-from,
.slide-leave-to {
  width: 0;
  opacity: 0;
}

.main-content::-webkit-scrollbar,
.tabs-content::-webkit-scrollbar,
.dashboard-panel::-webkit-scrollbar {
  width: 8px;
  height: 8px;
}

.main-content::-webkit-scrollbar-track,
.tabs-content::-webkit-scrollbar-track,
.dashboard-panel::-webkit-scrollbar-track {
  background: rgba(0, 0, 0, 0.2);
  border-radius: 4px;
}

.main-content::-webkit-scrollbar-thumb,
.tabs-content::-webkit-scrollbar-thumb,
.dashboard-panel::-webkit-scrollbar-thumb {
  background: rgba(255, 255, 255, 0.2);
  border-radius: 4px;
}

.main-content::-webkit-scrollbar-thumb:hover,
.tabs-content::-webkit-scrollbar-thumb:hover,
.dashboard-panel::-webkit-scrollbar-thumb:hover {
  background: rgba(255, 255, 255, 0.3);
}
</style>
