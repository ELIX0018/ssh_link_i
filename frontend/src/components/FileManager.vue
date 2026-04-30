<template>
  <div class="file-manager-container">
    <div class="fm-header">
      <div class="fm-nav-buttons">
        <button 
          class="fm-btn" 
          @click="goBack" 
          :disabled="currentPath === '/'"
          title="返回上级目录"
        >
          <span class="fm-icon">⬆</span>
        </button>
        <button 
          class="fm-btn" 
          @click="refreshCurrentDirectory"
          title="刷新"
        >
          <span class="fm-icon">🔄</span>
        </button>
        <button 
          class="fm-btn" 
          @click="goToHome"
          title="主目录"
        >
          <span class="fm-icon">🏠</span>
        </button>
      </div>
      
      <div class="fm-path-bar">
        <div class="fm-path" @click="showPathInput = true" v-if="!showPathInput">
          <span class="fm-path-item" v-for="(segment, index) in pathSegments" :key="index">
            <span 
              class="path-segment" 
              @click.stop="navigateToPath(segment.fullPath)"
            >
              {{ segment.name }}
            </span>
            <span class="path-separator" v-if="index < pathSegments.length - 1">/</span>
          </span>
        </div>
        <input 
          v-else
          v-model="pathInput"
          @keyup.enter="navigateToPathInput"
          @blur="showPathInput = false"
          class="path-input"
          ref="pathInputRef"
          autofocus
        />
      </div>
      
      <div class="fm-view-mode">
        <button 
          class="fm-btn" 
          :class="{ active: viewMode === 'list' }"
          @click="viewMode = 'list'"
          title="列表视图"
        >
          <span class="fm-icon">☰</span>
        </button>
        <button 
          class="fm-btn" 
          :class="{ active: viewMode === 'grid' }"
          @click="viewMode = 'grid'"
          title="图标视图"
        >
          <span class="fm-icon">⊞</span>
        </button>
      </div>
    </div>
    
    <div class="fm-body">
      <div class="fm-sidebar" v-if="showSidebar">
        <div class="sidebar-section">
          <div class="sidebar-title">常用位置</div>
          <div class="sidebar-item" @click="navigateToPath('/')">
            <span class="sidebar-icon">💻</span>
            <span class="sidebar-name">根目录</span>
          </div>
          <div class="sidebar-item" @click="navigateToPath(homeDirectory)">
            <span class="sidebar-icon">🏠</span>
            <span class="sidebar-name">主目录</span>
          </div>
          <div class="sidebar-item" v-for="fav in favorites" :key="fav.path" @click="navigateToPath(fav.path)">
            <span class="sidebar-icon">{{ fav.icon }}</span>
            <span class="sidebar-name">{{ fav.name }}</span>
          </div>
        </div>
      </div>
      
      <div class="fm-content">
        <div class="fm-loading" v-if="loading">
          <div class="loading-spinner"></div>
          <span class="loading-text">加载中...</span>
        </div>
        
        <div class="fm-error" v-else-if="error">
          <span class="error-icon">⚠️</span>
          <span class="error-text">{{ error }}</span>
        </div>
        
        <div class="fm-file-list" v-else :class="{ 'grid-view': viewMode === 'grid' }">
          <div 
            class="fm-file-item" 
            v-for="file in sortedFiles" 
            :key="file.full_path"
            :class="{ 'selected': selectedFile?.full_path === file.full_path, 'directory': file.type === 'directory' }"
            @click="selectFile(file)"
            @dblclick="openFile(file)"
          >
            <div class="file-icon">
              {{ getFileIcon(file) }}
            </div>
            <div class="file-info">
              <div class="file-name" :title="file.name">{{ file.name }}</div>
              <div class="file-details" v-if="viewMode === 'list'">
                <span class="file-size">{{ formatFileSize(file.size) }}</span>
                <span class="file-modified">{{ file.modified }}</span>
                <span class="file-permissions">{{ file.permissions }}</span>
              </div>
            </div>
          </div>
          
          <div class="fm-empty" v-if="sortedFiles.length === 0">
            <span class="empty-icon">📁</span>
            <span class="empty-text">该目录为空</span>
          </div>
        </div>
      </div>
    </div>
    
    <FileViewer 
      v-if="showFileViewer"
      :file="openedFile"
      :file-content="fileContent"
      :file-base64="fileBase64"
      :file-stream-url="fileStreamUrl"
      :loading="fileLoading"
      :error="fileError"
      @close="closeFileViewer"
    />
  </div>
</template>

<script>
import FileViewer from './FileViewer.vue'

export default {
  name: 'FileManager',
  components: {
    FileViewer
  },
  props: {
    socket: {
      type: Object,
      default: null
    },
    connected: {
      type: Boolean,
      default: false
    }
  },
  data() {
    return {
      currentPath: '/',
      files: [],
      loading: false,
      error: '',
      viewMode: 'list',
      showSidebar: true,
      showPathInput: false,
      pathInput: '',
      selectedFile: null,
      openedFile: null,
      showFileViewer: false,
      fileContent: null,
      fileBase64: null,
      fileStreamUrl: null,
      fileLoading: false,
      fileError: '',
      homeDirectory: '/',
      favorites: [
        { name: '临时目录', path: '/tmp', icon: '📋' },
        { name: '配置目录', path: '/etc', icon: '⚙️' },
        { name: '日志目录', path: '/var/log', icon: '📝' }
      ],
      history: []
    }
  },
  computed: {
    pathSegments() {
      if (this.currentPath === '/') {
        return [{ name: '/', fullPath: '/' }]
      }
      
      const parts = this.currentPath.split('/').filter(p => p)
      let currentFullPath = ''
      return parts.map((part, index) => {
        currentFullPath += '/' + part
        return {
          name: part,
          fullPath: currentFullPath
        }
      })
    },
    sortedFiles() {
      const directories = this.files.filter(f => f.type === 'directory')
      const files = this.files.filter(f => f.type !== 'directory')
      
      directories.sort((a, b) => a.name.localeCompare(b.name))
      files.sort((a, b) => a.name.localeCompare(b.name))
      
      return [...directories, ...files]
    }
  },
  watch: {
    connected(newVal) {
      if (newVal && this.socket) {
        this.initializeFileManager()
      }
    }
  },
  mounted() {
    if (this.connected && this.socket) {
      this.initializeFileManager()
    }
  },
  methods: {
    initializeFileManager() {
      this.getDirectoryInfo()
      this.loadDirectory('/')
      this.setupSocketListeners()
    },
    setupSocketListeners() {
      if (!this.socket) return
      
      this.socket.on('file_list', (data) => {
        this.loading = false
        if (data.error) {
          this.error = data.error
          this.files = []
        } else {
          this.error = ''
          this.files = data.files || []
        }
      })
      
      this.socket.on('file_content', (data) => {
        this.fileLoading = false
        if (data.error) {
          this.fileError = data.error
          this.fileContent = null
        } else {
          this.fileError = ''
          this.fileContent = data.content
        }
      })
      
      this.socket.on('file_base64', (data) => {
        this.fileLoading = false
        if (data.error) {
          this.fileError = data.error
          this.fileBase64 = null
        } else {
          this.fileError = ''
          this.fileBase64 = data.content
        }
      })
      
      this.socket.on('directory_info', (data) => {
        if (!data.error) {
          this.homeDirectory = data.home || '/'
        }
      })
    },
    loadDirectory(path) {
      if (!this.socket || !this.connected) {
        this.error = '未连接SSH'
        return
      }
      
      this.loading = true
      this.error = ''
      this.selectedFile = null
      
      if (this.currentPath !== path) {
        this.history.push(this.currentPath)
      }
      this.currentPath = path
      
      this.socket.emit('get_file_list', { path: path })
    },
    getDirectoryInfo() {
      if (!this.socket || !this.connected) return
      this.socket.emit('get_directory_info')
    },
    refreshCurrentDirectory() {
      this.loadDirectory(this.currentPath)
    },
    goBack() {
      if (this.history.length > 0) {
        const previousPath = this.history.pop()
        this.currentPath = previousPath
        this.loadDirectory(previousPath)
      } else if (this.currentPath !== '/') {
        const parentPath = this.currentPath.substring(0, this.currentPath.lastIndexOf('/')) || '/'
        this.loadDirectory(parentPath)
      }
    },
    goToHome() {
      this.loadDirectory(this.homeDirectory)
    },
    navigateToPath(path) {
      this.loadDirectory(path)
    },
    navigateToPathInput() {
      if (this.pathInput.trim()) {
        this.loadDirectory(this.pathInput.trim())
      }
      this.showPathInput = false
    },
    selectFile(file) {
      this.selectedFile = file
    },
    openFile(file) {
      if (file.type === 'directory') {
        this.loadDirectory(file.full_path)
        return
      }
      
      this.openedFile = file
      this.showFileViewer = true
      this.fileContent = null
      this.fileBase64 = null
      this.fileStreamUrl = null
      this.fileError = ''
      
      const ext = file.extension.toLowerCase()
      const textExtensions = ['txt', 'json', 'js', 'ts', 'html', 'css', 'scss', 'vue', 'py', 'java', 'c', 'cpp', 'h', 'go', 'rs', 'sh', 'bat', 'cmd', 'md', 'markdown', 'yaml', 'yml', 'xml', 'ini', 'conf', 'cfg', 'gitignore', 'log', 'sql', 'php', 'rb', 'pl', 'pm']
      const imageExtensions = ['jpg', 'jpeg', 'png', 'gif', 'bmp', 'webp', 'svg', 'ico']
      const videoExtensions = ['mp4', 'webm', 'ogg', 'mov', 'avi', 'mkv']
      const audioExtensions = ['mp3', 'wav', 'ogg', 'flac', 'aac', 'm4a']
      
      if (textExtensions.includes(ext) || (!ext && file.size < 1024 * 100)) {
        this.fileLoading = true
        this.socket.emit('read_file', { path: file.full_path })
      } else if (imageExtensions.includes(ext)) {
        this.fileLoading = true
        this.socket.emit('get_file_base64', { path: file.full_path })
      } else if (videoExtensions.includes(ext) || audioExtensions.includes(ext)) {
        if (this.socket && this.socket.id) {
          const apiBase = '/api'
          const streamUrl = `${apiBase}/file-stream?sid=${encodeURIComponent(this.socket.id)}&path=${encodeURIComponent(file.full_path)}`
          this.fileStreamUrl = streamUrl
          this.fileLoading = false
        } else {
          this.fileError = '无法获取流式播放地址'
        }
      } else {
        this.fileError = '该文件类型无法直接预览'
      }
    },
    closeFileViewer() {
      this.showFileViewer = false
      this.openedFile = null
      this.fileContent = null
      this.fileBase64 = null
      this.fileStreamUrl = null
      this.fileError = ''
    },
    getFileIcon(file) {
      if (file.type === 'directory') {
        return '📁'
      }
      
      const ext = file.extension.toLowerCase()
      
      const iconMap = {
        'txt': '📄',
        'md': '📝',
        'json': '📋',
        'js': '💛',
        'ts': '💙',
        'vue': '💚',
        'py': '🐍',
        'java': '☕',
        'go': '🐹',
        'rs': '🦀',
        'html': '🌐',
        'css': '🎨',
        'jpg': '🖼️',
        'jpeg': '🖼️',
        'png': '🖼️',
        'gif': '🖼️',
        'svg': '🖼️',
        'bmp': '🖼️',
        'webp': '🖼️',
        'mp4': '🎬',
        'webm': '🎬',
        'mov': '🎬',
        'avi': '🎬',
        'mkv': '🎬',
        'mp3': '🎵',
        'wav': '🎵',
        'ogg': '🎵',
        'flac': '🎵',
        'aac': '🎵',
        'm4a': '🎵',
        'zip': '📦',
        'rar': '📦',
        '7z': '📦',
        'tar': '📦',
        'gz': '📦',
        'exe': '⚙️',
        'sh': '⚙️',
        'bat': '⚙️',
        'cmd': '⚙️',
        'ini': '⚙️',
        'conf': '⚙️',
        'cfg': '⚙️',
        'yaml': '⚙️',
        'yml': '⚙️',
        'xml': '📰',
        'sql': '🗃️',
        'log': '📝'
      }
      
      return iconMap[ext] || '📄'
    },
    formatFileSize(bytes) {
      if (bytes === 0) return '0 B'
      
      const k = 1024
      const sizes = ['B', 'KB', 'MB', 'GB', 'TB']
      const i = Math.floor(Math.log(bytes) / Math.log(k))
      
      return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i]
    }
  }
}
</script>

<style scoped>
.file-manager-container {
  display: flex;
  flex-direction: column;
  height: 100%;
  background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
  border-radius: 16px;
  overflow: hidden;
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
}

.fm-header {
  display: flex;
  align-items: center;
  padding: 12px 16px;
  background: rgba(15, 52, 96, 0.6);
  border-bottom: 1px solid rgba(255, 255, 255, 0.1);
  gap: 12px;
}

.fm-nav-buttons {
  display: flex;
  gap: 8px;
}

.fm-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 36px;
  height: 36px;
  border: none;
  border-radius: 10px;
  background: rgba(255, 255, 255, 0.1);
  color: #fff;
  cursor: pointer;
  transition: all 0.2s ease;
}

.fm-btn:hover:not(:disabled) {
  background: rgba(233, 69, 96, 0.3);
  transform: scale(1.05);
}

.fm-btn:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.fm-btn.active {
  background: #e94560;
}

.fm-icon {
  font-size: 16px;
}

.fm-path-bar {
  flex: 1;
  background: rgba(0, 0, 0, 0.2);
  border-radius: 10px;
  padding: 8px 14px;
  min-height: 36px;
  display: flex;
  align-items: center;
}

.fm-path {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  cursor: pointer;
}

.path-segment {
  color: #4ec9b0;
  padding: 4px 8px;
  border-radius: 6px;
  cursor: pointer;
  transition: all 0.2s ease;
}

.path-segment:hover {
  background: rgba(233, 69, 96, 0.3);
}

.path-separator {
  color: rgba(255, 255, 255, 0.4);
  margin: 0 4px;
}

.path-input {
  width: 100%;
  background: transparent;
  border: none;
  outline: none;
  color: #fff;
  font-size: 14px;
}

.fm-view-mode {
  display: flex;
  gap: 8px;
}

.fm-body {
  display: flex;
  flex: 1;
  overflow: hidden;
}

.fm-sidebar {
  width: 200px;
  background: rgba(0, 0, 0, 0.15);
  border-right: 1px solid rgba(255, 255, 255, 0.1);
  padding: 16px;
  overflow-y: auto;
}

.sidebar-section {
  margin-bottom: 24px;
}

.sidebar-title {
  font-size: 12px;
  color: rgba(255, 255, 255, 0.5);
  text-transform: uppercase;
  letter-spacing: 1px;
  margin-bottom: 12px;
  font-weight: 600;
}

.sidebar-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 10px;
  cursor: pointer;
  transition: all 0.2s ease;
  margin-bottom: 4px;
}

.sidebar-item:hover {
  background: rgba(233, 69, 96, 0.2);
}

.sidebar-icon {
  font-size: 18px;
}

.sidebar-name {
  color: #fff;
  font-size: 14px;
}

.fm-content {
  flex: 1;
  overflow: auto;
  padding: 16px;
}

.fm-loading {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  height: 100%;
  color: rgba(255, 255, 255, 0.6);
}

.loading-spinner {
  width: 40px;
  height: 40px;
  border: 3px solid rgba(255, 255, 255, 0.2);
  border-top-color: #e94560;
  border-radius: 50%;
  animation: spin 1s linear infinite;
  margin-bottom: 12px;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

.loading-text {
  font-size: 14px;
}

.fm-error {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  height: 100%;
  color: #dc3545;
  gap: 12px;
}

.error-icon {
  font-size: 48px;
}

.error-text {
  font-size: 14px;
}

.fm-file-list {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.fm-file-list.grid-view {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(120px, 1fr));
  gap: 16px;
}

.fm-file-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 16px;
  border-radius: 10px;
  cursor: pointer;
  transition: all 0.2s ease;
  border: 2px solid transparent;
}

.fm-file-item:hover {
  background: rgba(255, 255, 255, 0.05);
}

.fm-file-item.selected {
  background: rgba(233, 69, 96, 0.2);
  border-color: rgba(233, 69, 96, 0.5);
}

.grid-view .fm-file-item {
  flex-direction: column;
  padding: 16px;
  text-align: center;
}

.file-icon {
  font-size: 36px;
  flex-shrink: 0;
}

.grid-view .file-icon {
  font-size: 48px;
}

.file-info {
  flex: 1;
  min-width: 0;
}

.grid-view .file-info {
  text-align: center;
}

.file-name {
  color: #fff;
  font-size: 14px;
  font-weight: 500;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.file-details {
  display: flex;
  gap: 16px;
  margin-top: 4px;
  font-size: 12px;
  color: rgba(255, 255, 255, 0.5);
}

.grid-view .file-details {
  display: none;
}

.fm-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  height: 200px;
  color: rgba(255, 255, 255, 0.4);
  gap: 12px;
}

.empty-icon {
  font-size: 64px;
  opacity: 0.5;
}

.empty-text {
  font-size: 16px;
}

.fm-sidebar::-webkit-scrollbar,
.fm-content::-webkit-scrollbar {
  width: 8px;
  height: 8px;
}

.fm-sidebar::-webkit-scrollbar-track,
.fm-content::-webkit-scrollbar-track {
  background: rgba(0, 0, 0, 0.2);
  border-radius: 4px;
}

.fm-sidebar::-webkit-scrollbar-thumb,
.fm-content::-webkit-scrollbar-thumb {
  background: rgba(255, 255, 255, 0.2);
  border-radius: 4px;
}

.fm-sidebar::-webkit-scrollbar-thumb:hover,
.fm-content::-webkit-scrollbar-thumb:hover {
  background: rgba(255, 255, 255, 0.3);
}
</style>
