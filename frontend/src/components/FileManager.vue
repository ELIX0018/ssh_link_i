<template>
  <div class="file-manager-container" @click="closeContextMenu">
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
      
      <div class="fm-path-bar" 
        @drop.prevent="handlePathBarDrop" 
        @dragover.prevent="handleDragOver"
        @dragenter="handleDragEnter"
        @dragleave="handleDragLeave"
        :class="{ 'drag-over': pathBarDragOver }"
      >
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
          <div class="sidebar-item" 
            @click="navigateToPath('/')"
            @drop.prevent="handleSidebarDrop('/', $event)"
            @dragover.prevent
            @dragenter="(e) => handleSidebarDragEnter(e, '/')"
            @dragleave="(e) => handleSidebarDragLeave(e, '/')"
            :class="{ 'drag-over': sidebarDragOver['/'] }"
          >
            <span class="sidebar-icon">💻</span>
            <span class="sidebar-name">根目录</span>
          </div>
          <div class="sidebar-item" 
            @click="navigateToPath(homeDirectory)"
            @drop.prevent="handleSidebarDrop(homeDirectory, $event)"
            @dragover.prevent
            @dragenter="(e) => handleSidebarDragEnter(e, homeDirectory)"
            @dragleave="(e) => handleSidebarDragLeave(e, homeDirectory)"
            :class="{ 'drag-over': sidebarDragOver[homeDirectory] }"
          >
            <span class="sidebar-icon">🏠</span>
            <span class="sidebar-name">主目录</span>
          </div>
          <div class="sidebar-item" 
            v-for="fav in favorites" 
            :key="fav.path" 
            @click="navigateToPath(fav.path)"
            @drop.prevent="handleSidebarDrop(fav.path, $event)"
            @dragover.prevent
            @dragenter="(e) => handleSidebarDragEnter(e, fav.path)"
            @dragleave="(e) => handleSidebarDragLeave(e, fav.path)"
            :class="{ 'drag-over': sidebarDragOver[fav.path] }"
          >
            <span class="sidebar-icon">{{ fav.icon }}</span>
            <span class="sidebar-name">{{ fav.name }}</span>
          </div>
        </div>
      </div>
      
      <div class="fm-content" 
        @drop.prevent="handleContentDrop" 
        @dragover.prevent="handleDragOver"
        @dragenter="handleDragEnter"
        @dragleave="handleDragLeave"
        :class="{ 'drag-over': contentDragOver }"
      >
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
            :class="{ 
              'selected': selectedFile?.full_path === file.full_path, 
              'directory': file.type === 'directory',
              'drag-over': dragOverFile === file.full_path,
              'renaming': renamingFile?.full_path === file.full_path
            }"
            @click="selectFile(file)"
            @dblclick="openFile(file)"
            @contextmenu.prevent="showContextMenu($event, file)"
            @drop.prevent="handleFileDrop(file, $event)"
            @dragover.prevent="handleFileDragOver(file, $event)"
            @dragenter="(e) => handleFileDragEnter(e, file)"
            @dragleave="(e) => handleFileDragLeave(e, file)"
            draggable="true"
            @dragstart="handleFileDragStart(file, $event)"
            @dragend="handleFileDragEnd"
          >
            <div class="file-icon">
              {{ getFileIcon(file) }}
            </div>
            <div class="file-info">
              <div v-if="renamingFile?.full_path === file.full_path" class="file-rename-input">
                <input 
                  ref="renameInput"
                  v-model="renameNewName"
                  @keyup.enter="confirmRename"
                  @keyup.esc="cancelRename"
                  @blur="cancelRename"
                  @click.stop
                  class="rename-input"
                />
              </div>
              <div v-else class="file-name" :title="file.name">{{ file.name }}</div>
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
            <span class="empty-hint">拖拽文件到此处上传</span>
          </div>
        </div>
      </div>
    </div>
    
    <div 
      v-if="showContextMenuFlag" 
      class="context-menu"
      :style="{ left: contextMenuX + 'px', top: contextMenuY + 'px' }"
      @click.stop
    >
      <div class="context-menu-item" @click="handleCopy">
        <span class="context-menu-icon">📋</span>
        <span class="context-menu-text">复制</span>
      </div>
      <div class="context-menu-item" @click="handleCut">
        <span class="context-menu-icon">✂️</span>
        <span class="context-menu-text">剪切</span>
      </div>
      <div class="context-menu-item" @click="handlePaste" v-if="clipboardData">
        <span class="context-menu-icon">📄</span>
        <span class="context-menu-text">粘贴</span>
      </div>
      <div class="context-menu-separator"></div>
      <div class="context-menu-item" @click="handleRename">
        <span class="context-menu-icon">✏️</span>
        <span class="context-menu-text">重命名</span>
      </div>
      <div class="context-menu-separator"></div>
      <div class="context-menu-item" @click="handleDownload">
        <span class="context-menu-icon">⬇️</span>
        <span class="context-menu-text">下载</span>
      </div>
    </div>
    
    <div v-if="showPasteContextMenu" 
      class="context-menu"
      :style="{ left: pasteMenuX + 'px', top: pasteMenuY + 'px' }"
      @click.stop
    >
      <div class="context-menu-item" @click="handlePasteFromContextMenu" v-if="clipboardData">
        <span class="context-menu-icon">📄</span>
        <span class="context-menu-text">粘贴</span>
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
    
    <div v-if="showUploadProgress" class="upload-overlay" @click.self="cancelUpload">
      <div class="upload-container">
        <div class="upload-header">
          <span class="upload-title">上传文件</span>
          <button class="upload-close" @click="cancelUpload">✕</button>
        </div>
        <div class="upload-progress-list">
          <div v-for="(file, index) in uploadFiles" :key="index" class="upload-progress-item">
            <span class="upload-file-name">{{ file.name }}</span>
            <div class="upload-progress-bar">
              <div class="upload-progress-fill" :style="{ width: file.progress + '%' }"></div>
            </div>
            <span class="upload-progress-text">{{ file.status }}</span>
          </div>
        </div>
        <div class="upload-footer">
          <span class="upload-status">{{ uploadStatus }}</span>
        </div>
      </div>
    </div>
    
    <div v-if="showDownloadConfirm" class="confirm-overlay" @click.self="showDownloadConfirm = false">
      <div class="confirm-container">
        <div class="confirm-header">
          <span class="confirm-title">确认下载</span>
        </div>
        <div class="confirm-body">
          <p>该文件夹包含 <strong>{{ downloadFileCount }}</strong> 个文件，是否继续下载？</p>
          <p class="confirm-hint">下载大量文件可能需要较长时间。</p>
        </div>
        <div class="confirm-footer">
          <button class="btn btn-secondary" @click="showDownloadConfirm = false">取消</button>
          <button class="btn btn-primary" @click="confirmDownload">确认下载</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import FileViewer from './FileViewer.vue'
import axios from 'axios'

const API_BASE = '/api'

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
      history: [],
      showContextMenuFlag: false,
      contextMenuX: 0,
      contextMenuY: 0,
      contextMenuFile: null,
      clipboardData: null,
      clipboardAction: null,
      renamingFile: null,
      renameNewName: '',
      pathBarDragOver: false,
      contentDragOver: false,
      dragOverFile: null,
      sidebarDragOver: {},
      showUploadProgress: false,
      uploadFiles: [],
      uploadStatus: '',
      showDownloadConfirm: false,
      downloadFileCount: 0,
      pendingDownloadFile: null,
      showPasteContextMenu: false,
      pasteMenuX: 0,
      pasteMenuY: 0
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
    },
    renamingFile(newVal) {
      if (newVal && this.$refs.renameInput) {
        this.$nextTick(() => {
          this.$refs.renameInput.focus()
          this.$refs.renameInput.select()
        })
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
      this.closeContextMenu()
      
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
          const streamUrl = `${API_BASE}/file-stream?sid=${encodeURIComponent(this.socket.id)}&path=${encodeURIComponent(file.full_path)}`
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
    },
    showContextMenu(event, file) {
      const menuWidth = 180
      const menuHeight = 220
      
      let x = event.clientX
      let y = event.clientY
      
      if (x + menuWidth > window.innerWidth) {
        x = window.innerWidth - menuWidth - 10
      }
      
      if (y + menuHeight > window.innerHeight) {
        y = window.innerHeight - menuHeight - 10
      }
      
      if (x < 10) x = 10
      if (y < 10) y = 10
      
      this.contextMenuX = x
      this.contextMenuY = y
      this.contextMenuFile = file
      this.selectedFile = file
      this.showContextMenuFlag = true
      this.showPasteContextMenu = false
    },
    closeContextMenu() {
      this.showContextMenuFlag = false
      this.showPasteContextMenu = false
      this.contextMenuFile = null
    },
    handleCopy() {
      if (this.contextMenuFile) {
        this.clipboardData = { ...this.contextMenuFile }
        this.clipboardAction = 'copy'
        this.closeContextMenu()
      }
    },
    handleCut() {
      if (this.contextMenuFile) {
        this.clipboardData = { ...this.contextMenuFile }
        this.clipboardAction = 'cut'
        this.closeContextMenu()
      }
    },
    handlePaste() {
      if (this.clipboardData) {
        this.performPaste(this.currentPath)
      }
      this.closeContextMenu()
    },
    handlePasteFromContextMenu() {
      if (this.clipboardData) {
        this.performPaste(this.currentPath)
      }
      this.showPasteContextMenu = false
    },
    async performPaste(targetPath) {
      if (!this.clipboardData || !this.socket || !this.socket.id) return
      
      try {
        const response = await axios.post(`${API_BASE}/file-operation`, {
          sid: this.socket.id,
          action: this.clipboardAction,
          source: this.clipboardData.full_path,
          target: targetPath
        })
        
        if (response.data.success) {
          if (this.clipboardAction === 'cut') {
            this.clipboardData = null
            this.clipboardAction = null
          }
          this.refreshCurrentDirectory()
        } else {
          alert('操作失败: ' + (response.data.error || '未知错误'))
        }
      } catch (error) {
        console.error('Paste error:', error)
        alert('操作失败: ' + (error.response?.data?.error || error.message))
      }
    },
    handleRename() {
      if (this.contextMenuFile) {
        this.renamingFile = this.contextMenuFile
        this.renameNewName = this.contextMenuFile.name
        this.closeContextMenu()
      }
    },
    async confirmRename() {
      if (!this.renamingFile || !this.renameNewName.trim()) {
        this.cancelRename()
        return
      }
      
      if (this.renameNewName === this.renamingFile.name) {
        this.cancelRename()
        return
      }
      
      try {
        const response = await axios.post(`${API_BASE}/file-operation`, {
          sid: this.socket.id,
          action: 'rename',
          source: this.renamingFile.full_path,
          newName: this.renameNewName
        })
        
        if (response.data.success) {
          this.refreshCurrentDirectory()
        } else {
          alert('重命名失败: ' + (response.data.error || '未知错误'))
        }
      } catch (error) {
        console.error('Rename error:', error)
        alert('重命名失败: ' + (error.response?.data?.error || error.message))
      }
      
      this.cancelRename()
    },
    cancelRename() {
      this.renamingFile = null
      this.renameNewName = ''
    },
    handleDownload() {
      if (this.contextMenuFile) {
        this.initiateDownload(this.contextMenuFile)
      }
      this.closeContextMenu()
    },
    initiateDownload(file) {
      if (file.type === 'directory') {
        this.checkFolderFileCount(file)
      } else {
        this.downloadFile(file)
      }
    },
    async checkFolderFileCount(file) {
      try {
        const response = await axios.post(`${API_BASE}/count-files`, {
          sid: this.socket.id,
          path: file.full_path
        })
        
        if (response.data.success) {
          const count = response.data.count
          if (count > 10) {
            this.pendingDownloadFile = file
            this.downloadFileCount = count
            this.showDownloadConfirm = true
          } else {
            this.downloadFolder(file)
          }
        } else {
          alert('获取文件数量失败: ' + (response.data.error || '未知错误'))
        }
      } catch (error) {
        console.error('Count files error:', error)
        alert('获取文件数量失败: ' + (error.response?.data?.error || error.message))
      }
    },
    confirmDownload() {
      this.showDownloadConfirm = false
      if (this.pendingDownloadFile) {
        this.downloadFolder(this.pendingDownloadFile)
        this.pendingDownloadFile = null
      }
    },
    downloadFile(file) {
      if (!this.socket || !this.socket.id) return
      
      const url = `${API_BASE}/download-file?sid=${encodeURIComponent(this.socket.id)}&path=${encodeURIComponent(file.full_path)}`
      
      const link = document.createElement('a')
      link.href = url
      link.download = file.name
      document.body.appendChild(link)
      link.click()
      document.body.removeChild(link)
    },
    downloadFolder(file) {
      if (!this.socket || !this.socket.id) return
      
      const url = `${API_BASE}/download-folder?sid=${encodeURIComponent(this.socket.id)}&path=${encodeURIComponent(file.full_path)}`
      
      const link = document.createElement('a')
      link.href = url
      link.download = file.name + '.zip'
      document.body.appendChild(link)
      link.click()
      document.body.removeChild(link)
    },
    handleDragOver(event) {
    },
    handleDragEnter(event) {
    },
    handleDragLeave(event) {
    },
    handleFileDragStart(file, event) {
      event.dataTransfer.setData('text/plain', JSON.stringify(file))
      event.dataTransfer.effectAllowed = 'move'
    },
    handleFileDragEnd(event) {
      this.dragOverFile = null
    },
    handleFileDragOver(file) {
      if (file.type === 'directory') {
        this.dragOverFile = file.full_path
      }
    },
    handleFileDragEnter(event, file) {
      if (file.type === 'directory') {
        this.dragOverFile = file.full_path
      }
    },
    handleFileDragLeave(event, file) {
      if (this.dragOverFile === file.full_path) {
        this.dragOverFile = null
      }
    },
    handleFileDrop(targetFile, event) {
      event.stopPropagation()
      this.dragOverFile = null
      
      if (event.dataTransfer.files.length > 0) {
        if (targetFile.type === 'directory') {
          this.uploadFilesToPath(event.dataTransfer.files, targetFile.full_path)
        }
        return
      }
      
      const fileData = event.dataTransfer.getData('text/plain')
      if (fileData && targetFile.type === 'directory') {
        try {
          const sourceFile = JSON.parse(fileData)
          if (sourceFile.full_path !== targetFile.full_path) {
            this.moveFile(sourceFile, targetFile.full_path)
          }
        } catch (e) {
          console.error('Parse file data error:', e)
        }
      }
    },
    handleContentDrop(event) {
      this.contentDragOver = false
      
      if (event.dataTransfer.files.length > 0) {
        this.uploadFilesToPath(event.dataTransfer.files, this.currentPath)
        return
      }
      
      const fileData = event.dataTransfer.getData('text/plain')
      if (fileData) {
        try {
          const sourceFile = JSON.parse(fileData)
          const parentDir = this.getParentDir(sourceFile.full_path)
          if (parentDir !== this.currentPath) {
            this.moveFile(sourceFile, this.currentPath)
          }
        } catch (e) {
          console.error('Parse file data error:', e)
        }
      }
    },
    handlePathBarDrop(event) {
      this.pathBarDragOver = false
      
      if (event.dataTransfer.files.length > 0) {
        this.uploadFilesToPath(event.dataTransfer.files, this.currentPath)
        return
      }
      
      const fileData = event.dataTransfer.getData('text/plain')
      if (fileData) {
        try {
          const sourceFile = JSON.parse(fileData)
          const parentDir = this.getParentDir(sourceFile.full_path)
          if (parentDir !== this.currentPath) {
            this.moveFile(sourceFile, this.currentPath)
          }
        } catch (e) {
          console.error('Parse file data error:', e)
        }
      }
    },
    handleSidebarDrop(targetPath, event) {
      event.stopPropagation()
      this.sidebarDragOver = { ...this.sidebarDragOver, [targetPath]: false }
      
      if (event.dataTransfer.files.length > 0) {
        this.uploadFilesToPath(event.dataTransfer.files, targetPath)
        return
      }
      
      const fileData = event.dataTransfer.getData('text/plain')
      if (fileData) {
        try {
          const sourceFile = JSON.parse(fileData)
          const parentDir = this.getParentDir(sourceFile.full_path)
          if (parentDir !== targetPath) {
            this.moveFile(sourceFile, targetPath)
          }
        } catch (e) {
          console.error('Parse file data error:', e)
        }
      }
    },
    handleSidebarDragEnter(event, path) {
      this.sidebarDragOver = { ...this.sidebarDragOver, [path]: true }
    },
    handleSidebarDragLeave(event, path) {
      this.sidebarDragOver = { ...this.sidebarDragOver, [path]: false }
    },
    getParentDir(path) {
      const parts = path.split('/').filter(p => p)
      if (parts.length <= 1) return '/'
      parts.pop()
      return '/' + parts.join('/')
    },
    async moveFile(sourceFile, targetPath) {
      if (!this.socket || !this.socket.id) return
      
      try {
        const response = await axios.post(`${API_BASE}/file-operation`, {
          sid: this.socket.id,
          action: 'move',
          source: sourceFile.full_path,
          target: targetPath
        })
        
        if (response.data.success) {
          this.refreshCurrentDirectory()
        } else {
          alert('移动失败: ' + (response.data.error || '未知错误'))
        }
      } catch (error) {
        console.error('Move error:', error)
        alert('移动失败: ' + (error.response?.data?.error || error.message))
      }
    },
    async uploadFilesToPath(files, targetPath) {
      if (!this.socket || !this.socket.id || files.length === 0) return
      
      this.uploadFiles = Array.from(files).map(file => ({
        name: file.name,
        size: file.size,
        progress: 0,
        status: '等待中',
        file: file
      }))
      
      this.showUploadProgress = true
      this.uploadStatus = '准备上传...'
      
      for (let i = 0; i < this.uploadFiles.length; i++) {
        const uploadFile = this.uploadFiles[i]
        uploadFile.status = '上传中'
        uploadFile.progress = 0
        
        const formData = new FormData()
        formData.append('sid', this.socket.id)
        formData.append('targetPath', targetPath)
        formData.append('file', uploadFile.file)
        
        try {
          const response = await axios.post(`${API_BASE}/upload-file`, formData, {
            headers: {
              'Content-Type': 'multipart/form-data'
            },
            onUploadProgress: (progressEvent) => {
              if (progressEvent.total) {
                uploadFile.progress = Math.round((progressEvent.loaded * 100) / progressEvent.total)
              }
            }
          })
          
          if (response.data.success) {
            uploadFile.status = '完成'
            uploadFile.progress = 100
          } else {
            uploadFile.status = '失败: ' + (response.data.error || '未知错误')
          }
        } catch (error) {
          console.error('Upload error:', error)
          uploadFile.status = '失败: ' + (error.response?.data?.error || error.message)
        }
      }
      
      this.uploadStatus = '上传完成'
      this.refreshCurrentDirectory()
    },
    cancelUpload() {
      this.showUploadProgress = false
      this.uploadFiles = []
      this.uploadStatus = ''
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
  position: relative;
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
  border: 2px solid transparent;
  transition: all 0.2s ease;
}

.fm-path-bar.drag-over {
  border-color: #4ec9b0;
  background: rgba(78, 201, 176, 0.1);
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
  border: 2px solid transparent;
}

.sidebar-item:hover {
  background: rgba(233, 69, 96, 0.2);
}

.sidebar-item.drag-over {
  border-color: #4ec9b0;
  background: rgba(78, 201, 176, 0.1);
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
  border: 2px solid transparent;
  transition: all 0.2s ease;
}

.fm-content.drag-over {
  border-color: #4ec9b0;
  background: rgba(78, 201, 176, 0.05);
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
  user-select: none;
}

.fm-file-item:hover {
  background: rgba(255, 255, 255, 0.05);
}

.fm-file-item.selected {
  background: rgba(233, 69, 96, 0.2);
  border-color: rgba(233, 69, 96, 0.5);
}

.fm-file-item.drag-over {
  border-color: #4ec9b0;
  background: rgba(78, 201, 176, 0.1);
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

.file-rename-input {
  width: 100%;
}

.rename-input {
  width: 100%;
  background: rgba(0, 0, 0, 0.3);
  border: 1px solid #4ec9b0;
  border-radius: 4px;
  padding: 4px 8px;
  color: #fff;
  font-size: 14px;
  outline: none;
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
  gap: 8px;
}

.empty-icon {
  font-size: 64px;
  opacity: 0.5;
}

.empty-text {
  font-size: 16px;
}

.empty-hint {
  font-size: 12px;
  opacity: 0.7;
}

.context-menu {
  position: fixed;
  background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
  border: 1px solid rgba(255, 255, 255, 0.1);
  border-radius: 12px;
  padding: 8px 0;
  min-width: 160px;
  z-index: 1000;
  box-shadow: 0 10px 40px rgba(0, 0, 0, 0.5);
}

.context-menu-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 16px;
  cursor: pointer;
  transition: all 0.2s ease;
}

.context-menu-item:hover {
  background: rgba(233, 69, 96, 0.2);
}

.context-menu-icon {
  font-size: 16px;
  width: 20px;
  text-align: center;
}

.context-menu-text {
  color: #fff;
  font-size: 14px;
}

.context-menu-separator {
  height: 1px;
  background: rgba(255, 255, 255, 0.1);
  margin: 4px 12px;
}

.upload-overlay,
.confirm-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.7);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1001;
}

.upload-container,
.confirm-container {
  background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
  border-radius: 16px;
  min-width: 400px;
  max-width: 600px;
  max-height: 80vh;
  display: flex;
  flex-direction: column;
  box-shadow: 0 20px 60px rgba(0, 0, 0, 0.5);
}

.upload-header,
.confirm-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px 20px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.1);
}

.upload-title,
.confirm-title {
  color: #fff;
  font-size: 16px;
  font-weight: 600;
}

.upload-close {
  background: none;
  border: none;
  color: rgba(255, 255, 255, 0.6);
  font-size: 20px;
  cursor: pointer;
  padding: 4px;
}

.upload-close:hover {
  color: #fff;
}

.upload-progress-list {
  flex: 1;
  overflow-y: auto;
  padding: 16px 20px;
}

.upload-progress-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 0;
  border-bottom: 1px solid rgba(255, 255, 255, 0.05);
}

.upload-file-name {
  color: #fff;
  font-size: 14px;
  flex: 1;
  min-width: 0;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.upload-progress-bar {
  width: 100px;
  height: 8px;
  background: rgba(0, 0, 0, 0.3);
  border-radius: 4px;
  overflow: hidden;
}

.upload-progress-fill {
  height: 100%;
  background: linear-gradient(90deg, #e94560, #ff6b81);
  border-radius: 4px;
  transition: width 0.3s ease;
}

.upload-progress-text {
  color: rgba(255, 255, 255, 0.6);
  font-size: 12px;
  min-width: 80px;
  text-align: right;
}

.upload-footer {
  padding: 16px 20px;
  border-top: 1px solid rgba(255, 255, 255, 0.1);
}

.upload-status {
  color: #4ec9b0;
  font-size: 14px;
}

.confirm-body {
  padding: 24px 20px;
}

.confirm-body p {
  color: rgba(255, 255, 255, 0.8);
  font-size: 14px;
  margin: 0 0 12px 0;
}

.confirm-body p.confirm-hint {
  color: rgba(255, 255, 255, 0.5);
  font-size: 12px;
}

.confirm-body strong {
  color: #e94560;
}

.confirm-footer {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
  padding: 16px 20px;
  border-top: 1px solid rgba(255, 255, 255, 0.1);
}

.btn {
  padding: 10px 20px;
  border: none;
  border-radius: 8px;
  font-size: 14px;
  cursor: pointer;
  transition: all 0.2s ease;
}

.btn-secondary {
  background: rgba(255, 255, 255, 0.1);
  color: rgba(255, 255, 255, 0.8);
}

.btn-secondary:hover {
  background: rgba(255, 255, 255, 0.2);
}

.btn-primary {
  background: linear-gradient(135deg, #e94560, #ff6b81);
  color: #fff;
}

.btn-primary:hover {
  transform: scale(1.02);
  box-shadow: 0 4px 15px rgba(233, 69, 96, 0.4);
}

.fm-sidebar::-webkit-scrollbar,
.fm-content::-webkit-scrollbar,
.upload-progress-list::-webkit-scrollbar {
  width: 8px;
  height: 8px;
}

.fm-sidebar::-webkit-scrollbar-track,
.fm-content::-webkit-scrollbar-track,
.upload-progress-list::-webkit-scrollbar-track {
  background: rgba(0, 0, 0, 0.2);
  border-radius: 4px;
}

.fm-sidebar::-webkit-scrollbar-thumb,
.fm-content::-webkit-scrollbar-thumb,
.upload-progress-list::-webkit-scrollbar-thumb {
  background: rgba(255, 255, 255, 0.2);
  border-radius: 4px;
}

.fm-sidebar::-webkit-scrollbar-thumb:hover,
.fm-content::-webkit-scrollbar-thumb:hover,
.upload-progress-list::-webkit-scrollbar-thumb:hover {
  background: rgba(255, 255, 255, 0.3);
}
</style>
