<template>
  <div class="keys-container">
    <div class="keys-header">
      <div class="header-left">
        <h2>密钥管理</h2>
      </div>
      <div class="header-right">
        <button class="btn btn-secondary small" @click="goToSSH">返回终端</button>
        <button class="btn btn-danger small" @click="logout">退出登录</button>
      </div>
    </div>

    <div class="keys-content">
      <div class="keys-panel">
        <div class="panel-header">
          <h3>已保存的密钥</h3>
          <button class="btn btn-primary small" @click="showAddForm = true">添加新密钥</button>
        </div>

        <div v-if="loading" class="loading-container">
          <span class="loading"></span>
          <span class="loading-text">加载中...</span>
        </div>

        <div v-else-if="keys.length === 0" class="empty-state">
          <p>暂无保存的密钥</p>
          <p>点击上方"添加新密钥"按钮开始添加</p>
        </div>

        <div v-else class="keys-list">
          <div v-for="key in keys" :key="key.id" class="key-item">
            <div class="key-info">
              <h4>{{ key.name }}</h4>
              <p class="key-details">
                <span class="key-host">{{ key.username }}@{{ key.host }}:{{ key.port }}</span>
                <span class="key-auth">认证方式: {{ key.auth_type === 'password' ? '密码' : '密钥' }}</span>
              </p>
              <p class="key-date">创建时间: {{ formatDate(key.created_at) }}</p>
            </div>
            <div class="key-actions">
              <button class="btn btn-success small" @click="connectWithKey(key)">连接</button>
              <button class="btn btn-secondary small" @click="startEdit(key)">编辑</button>
              <button class="btn btn-danger small" @click="confirmDelete(key)">删除</button>
            </div>
          </div>
        </div>
      </div>
    </div>

    <div v-if="showAddForm || showEditForm" class="modal-overlay">
      <div class="modal">
        <div class="modal-header">
          <h3>{{ showEditForm ? '编辑密钥' : '添加新密钥' }}</h3>
          <button class="modal-close" @click="closeModal">&times;</button>
        </div>
        <div class="modal-body">
          <div v-if="error" class="error-message">{{ error }}</div>
          
          <div class="form-group">
            <label>密钥名称 *</label>
            <input 
              type="text" 
              v-model="formData.name" 
              placeholder="例如: 生产服务器"
            />
          </div>
          
          <div class="form-group">
            <label>主机地址 *</label>
            <input 
              type="text" 
              v-model="formData.host" 
              placeholder="例如: 192.168.1.100"
            />
          </div>
          
          <div class="form-group">
            <label>端口 *</label>
            <input 
              type="number" 
              v-model="formData.port" 
              placeholder="22"
            />
          </div>
          
          <div class="form-group">
            <label>用户名 *</label>
            <input 
              type="text" 
              v-model="formData.username" 
              placeholder="root"
            />
          </div>
          
          <div class="form-group">
            <label>认证方式</label>
            <select v-model="formData.auth_type">
              <option value="password">密码认证</option>
              <option value="key">密钥认证</option>
            </select>
          </div>
          
          <div v-if="formData.auth_type === 'password'" class="form-group">
            <label>密码 {{ showEditForm ? '(留空则不修改)' : '*' }}</label>
            <input 
              type="password" 
              v-model="formData.password" 
              placeholder="输入密码"
            />
          </div>
          
          <div v-if="formData.auth_type === 'key'" class="form-group">
            <label>私钥 {{ showEditForm ? '(留空则不修改)' : '*' }}</label>
            <textarea 
              v-model="formData.private_key" 
              placeholder="粘贴私钥内容"
            ></textarea>
          </div>
          
          <div v-if="formData.auth_type === 'key'" class="form-group">
            <label>密钥密码 (可选)</label>
            <input 
              type="password" 
              v-model="formData.passphrase" 
              placeholder="如果密钥有密码"
            />
          </div>
        </div>
        <div class="modal-footer">
          <button class="btn btn-secondary" @click="closeModal">取消</button>
          <button class="btn btn-primary" @click="saveKey" :disabled="saving">
            <span v-if="saving" class="loading"></span>
            <span v-else>{{ showEditForm ? '保存修改' : '添加密钥' }}</span>
          </button>
        </div>
      </div>
    </div>

    <div v-if="showDeleteConfirm" class="modal-overlay">
      <div class="modal">
        <div class="modal-header">
          <h3>确认删除</h3>
          <button class="modal-close" @click="showDeleteConfirm = false">&times;</button>
        </div>
        <div class="modal-body">
          <p>确定要删除密钥 "<strong>{{ keyToDelete?.name }}</strong>" 吗？</p>
          <p class="warning">此操作不可撤销！</p>
        </div>
        <div class="modal-footer">
          <button class="btn btn-secondary" @click="showDeleteConfirm = false">取消</button>
          <button class="btn btn-danger" @click="deleteKey" :disabled="deleting">
            <span v-if="deleting" class="loading"></span>
            <span v-else>确认删除</span>
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import axios from 'axios'

export default {
  name: 'KeyManagement',
  data() {
    return {
      keys: [],
      loading: false,
      error: '',
      showAddForm: false,
      showEditForm: false,
      showDeleteConfirm: false,
      keyToDelete: null,
      deleting: false,
      saving: false,
      editingKey: null,
      formData: {
        name: '',
        host: '',
        port: 22,
        username: '',
        auth_type: 'password',
        password: '',
        private_key: '',
        passphrase: ''
      }
    }
  },
  created() {
    this.loadKeys()
  },
  methods: {
    async loadKeys() {
      this.loading = true
      try {
        const token = localStorage.getItem('token')
        const response = await axios.get('/api/ssh-keys', {
          headers: { Authorization: `Bearer ${token}` }
        })
        this.keys = response.data
      } catch (error) {
        console.error('加载密钥失败:', error)
      } finally {
        this.loading = false
      }
    },
    formatDate(dateString) {
      if (!dateString) return ''
      const date = new Date(dateString)
      return date.toLocaleString('zh-CN')
    },
    connectWithKey(key) {
      localStorage.setItem('selectedKeyId', key.id)
      this.$router.push('/ssh')
    },
    startEdit(key) {
      this.editingKey = key
      this.formData = {
        name: key.name,
        host: key.host,
        port: key.port,
        username: key.username,
        auth_type: key.auth_type,
        password: '',
        private_key: '',
        passphrase: ''
      }
      this.showEditForm = true
      this.error = ''
    },
    closeModal() {
      this.showAddForm = false
      this.showEditForm = false
      this.error = ''
      this.resetForm()
    },
    resetForm() {
      this.formData = {
        name: '',
        host: '',
        port: 22,
        username: '',
        auth_type: 'password',
        password: '',
        private_key: '',
        passphrase: ''
      }
      this.editingKey = null
    },
    async saveKey() {
      if (!this.formData.name || !this.formData.host || !this.formData.username) {
        this.error = '请填写必填字段'
        return
      }

      if (this.formData.auth_type === 'password') {
        if (!this.showEditForm && !this.formData.password) {
          this.error = '请输入密码'
          return
        }
      } else {
        if (!this.showEditForm && !this.formData.private_key) {
          this.error = '请输入私钥'
          return
        }
      }

      this.saving = true
      this.error = ''

      try {
        const token = localStorage.getItem('token')
        const data = { ...this.formData }

        if (this.showEditForm) {
          if (data.auth_type === 'password' && !data.password) {
            delete data.password
          }
          if (data.auth_type === 'key' && !data.private_key) {
            delete data.private_key
          }

          await axios.put(`/api/ssh-keys/${this.editingKey.id}`, data, {
            headers: { Authorization: `Bearer ${token}` }
          })
        } else {
          await axios.post('/api/ssh-keys', data, {
            headers: { Authorization: `Bearer ${token}` }
          })
        }

        await this.loadKeys()
        this.closeModal()
      } catch (error) {
        if (error.response && error.response.data) {
          this.error = error.response.data.msg || '操作失败'
        } else {
          this.error = '网络错误，请重试'
        }
      } finally {
        this.saving = false
      }
    },
    confirmDelete(key) {
      this.keyToDelete = key
      this.showDeleteConfirm = true
    },
    async deleteKey() {
      if (!this.keyToDelete) return

      this.deleting = true
      try {
        const token = localStorage.getItem('token')
        await axios.delete(`/api/ssh-keys/${this.keyToDelete.id}`, {
          headers: { Authorization: `Bearer ${token}` }
        })

        await this.loadKeys()
        this.showDeleteConfirm = false
        this.keyToDelete = null
      } catch (error) {
        console.error('删除失败:', error)
      } finally {
        this.deleting = false
      }
    },
    goToSSH() {
      this.$router.push('/ssh')
    },
    logout() {
      localStorage.removeItem('token')
      localStorage.removeItem('username')
      this.$router.push('/login')
    }
  }
}
</script>

<style scoped>
.keys-container {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
}

.keys-header {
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

.btn.small {
  width: auto;
  padding: 8px 16px;
  font-size: 14px;
}

.keys-content {
  flex: 1;
  padding: 20px;
  overflow: auto;
}

.keys-panel {
  background: #16213e;
  border-radius: 10px;
  padding: 20px;
  max-width: 1000px;
  margin: 0 auto;
}

.panel-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
  padding-bottom: 15px;
  border-bottom: 1px solid #0f3460;
}

.panel-header h3 {
  color: #eee;
  margin: 0;
}

.loading-container {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 60px;
  gap: 15px;
}

.loading-text {
  color: #aaa;
}

.empty-state {
  text-align: center;
  padding: 60px;
  color: #aaa;
}

.empty-state p {
  margin: 10px 0;
}

.keys-list {
  display: flex;
  flex-direction: column;
  gap: 15px;
}

.key-item {
  background: #0f3460;
  border-radius: 8px;
  padding: 20px;
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 20px;
  transition: box-shadow 0.3s;
}

.key-item:hover {
  box-shadow: 0 4px 15px rgba(0, 0, 0, 0.2);
}

.key-info {
  flex: 1;
}

.key-info h4 {
  color: #e94560;
  margin: 0 0 10px 0;
  font-size: 18px;
}

.key-details {
  display: flex;
  flex-wrap: wrap;
  gap: 20px;
  margin: 0 0 8px 0;
}

.key-host {
  color: #4ec9b0;
  font-family: monospace;
  font-size: 14px;
}

.key-auth {
  color: #aaa;
  font-size: 14px;
}

.key-date {
  color: #666;
  font-size: 12px;
  margin: 0;
}

.key-actions {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
  justify-content: flex-end;
}

.modal-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.7);
  display: flex;
  justify-content: center;
  align-items: center;
  z-index: 1000;
  padding: 20px;
}

.modal {
  background: #16213e;
  border-radius: 10px;
  width: 100%;
  max-width: 600px;
  max-height: 90vh;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
}

.modal-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 20px;
  border-bottom: 1px solid #0f3460;
}

.modal-header h3 {
  margin: 0;
  color: #e94560;
}

.modal-close {
  background: none;
  border: none;
  color: #aaa;
  font-size: 28px;
  cursor: pointer;
  line-height: 1;
  padding: 0;
}

.modal-close:hover {
  color: #fff;
}

.modal-body {
  padding: 20px;
}

.modal-footer {
  display: flex;
  justify-content: flex-end;
  gap: 15px;
  padding: 20px;
  border-top: 1px solid #0f3460;
}

.modal-footer .btn {
  width: auto;
  padding: 10px 25px;
}

.warning {
  color: #dc3545;
  font-weight: bold;
  margin-top: 15px;
}
</style>
