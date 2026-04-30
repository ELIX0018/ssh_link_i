<template>
  <div class="file-viewer-overlay" @click.self="$emit('close')">
    <div class="file-viewer-container">
      <div class="fv-header">
        <div class="fv-title">
          <span class="fv-icon">{{ fileIcon }}</span>
          <span class="fv-name">{{ file?.name || '文件查看器' }}</span>
        </div>
        <div class="fv-actions">
          <span class="fv-path" :title="file?.full_path">{{ file?.full_path || '' }}</span>
          <button class="fv-close-btn" @click="$emit('close')" title="关闭">
            <span>✕</span>
          </button>
        </div>
      </div>
      
      <div class="fv-body">
        <div class="fv-loading" v-if="loading">
          <div class="loading-spinner"></div>
          <span class="loading-text">加载文件中...</span>
        </div>
        
        <div class="fv-error" v-else-if="error">
          <span class="error-icon">⚠️</span>
          <span class="error-text">{{ error }}</span>
        </div>
        
        <div class="fv-content" v-else>
          <div class="text-viewer" v-if="fileType === 'text'">
            <pre>{{ fileContent }}</pre>
          </div>
          
          <div class="image-viewer" v-else-if="fileType === 'image'">
            <img :src="imageDataUrl" :alt="file?.name" @click.stop="" />
          </div>
          
          <div class="video-viewer" v-else-if="fileType === 'video'">
            <video 
              controls 
              :src="videoDataUrl" 
              class="video-player"
              preload="metadata"
            >
              您的浏览器不支持视频播放
            </video>
          </div>
          
          <div class="audio-viewer" v-else-if="fileType === 'audio'">
            <div class="audio-container">
              <span class="audio-icon">🎵</span>
              <audio 
                controls 
                :src="audioDataUrl" 
                class="audio-player"
                preload="metadata"
              >
                您的浏览器不支持音频播放
              </audio>
            </div>
          </div>
          
          <div class="unsupported-viewer" v-else>
            <span class="unsupported-icon">📄</span>
            <span class="unsupported-text">该文件类型无法预览</span>
            <span class="unsupported-detail">文件名: {{ file?.name }}</span>
            <span class="unsupported-detail">文件大小: {{ formatFileSize(file?.size || 0) }}</span>
          </div>
        </div>
      </div>
      
      <div class="fv-footer" v-if="file">
        <div class="fv-info">
          <span class="fv-info-item">
            <span class="fv-info-label">大小:</span>
            <span class="fv-info-value">{{ formatFileSize(file.size) }}</span>
          </span>
          <span class="fv-info-item">
            <span class="fv-info-label">修改时间:</span>
            <span class="fv-info-value">{{ file.modified || '未知' }}</span>
          </span>
          <span class="fv-info-item">
            <span class="fv-info-label">权限:</span>
            <span class="fv-info-value">{{ file.permissions || '未知' }}</span>
          </span>
          <span class="fv-info-item">
            <span class="fv-info-label">所有者:</span>
            <span class="fv-info-value">{{ file.owner || '未知' }}:{{ file.group || '未知' }}</span>
          </span>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
export default {
  name: 'FileViewer',
  props: {
    file: {
      type: Object,
      default: null
    },
    fileContent: {
      type: String,
      default: null
    },
    fileBase64: {
      type: String,
      default: null
    },
    fileStreamUrl: {
      type: String,
      default: null
    },
    loading: {
      type: Boolean,
      default: false
    },
    error: {
      type: String,
      default: ''
    }
  },
  computed: {
    fileType() {
      if (!this.file) return 'unknown'
      
      const ext = (this.file.extension || '').toLowerCase()
      
      const textExtensions = ['txt', 'json', 'js', 'ts', 'html', 'css', 'scss', 'vue', 'py', 'java', 'c', 'cpp', 'h', 'go', 'rs', 'sh', 'bat', 'cmd', 'md', 'markdown', 'yaml', 'yml', 'xml', 'ini', 'conf', 'cfg', 'gitignore', 'log', 'sql', 'php', 'rb', 'pl', 'pm']
      const imageExtensions = ['jpg', 'jpeg', 'png', 'gif', 'bmp', 'webp', 'svg', 'ico']
      const videoExtensions = ['mp4', 'webm', 'ogg', 'mov', 'avi', 'mkv']
      const audioExtensions = ['mp3', 'wav', 'ogg', 'flac', 'aac', 'm4a']
      
      if (textExtensions.includes(ext)) {
        return 'text'
      } else if (imageExtensions.includes(ext)) {
        return 'image'
      } else if (videoExtensions.includes(ext)) {
        return 'video'
      } else if (audioExtensions.includes(ext)) {
        return 'audio'
      }
      
      return 'unknown'
    },
    fileIcon() {
      if (!this.file) return '📄'
      
      const ext = (this.file.extension || '').toLowerCase()
      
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
        'm4a': '🎵'
      }
      
      return iconMap[ext] || '📄'
    },
    mimeType() {
      if (!this.file) return 'application/octet-stream'
      
      const ext = (this.file.extension || '').toLowerCase()
      
      const mimeMap = {
        'jpg': 'image/jpeg',
        'jpeg': 'image/jpeg',
        'png': 'image/png',
        'gif': 'image/gif',
        'bmp': 'image/bmp',
        'webp': 'image/webp',
        'svg': 'image/svg+xml',
        'ico': 'image/x-icon',
        'mp4': 'video/mp4',
        'webm': 'video/webm',
        'ogg': 'video/ogg',
        'mov': 'video/quicktime',
        'avi': 'video/x-msvideo',
        'mkv': 'video/x-matroska',
        'mp3': 'audio/mpeg',
        'wav': 'audio/wav',
        'flac': 'audio/flac',
        'aac': 'audio/aac',
        'm4a': 'audio/mp4'
      }
      
      return mimeMap[ext] || 'application/octet-stream'
    },
    imageDataUrl() {
      if (!this.fileBase64) return ''
      return `data:${this.mimeType};base64,${this.fileBase64}`
    },
    videoDataUrl() {
      if (this.fileStreamUrl) {
        return this.fileStreamUrl
      }
      if (!this.fileBase64) return ''
      return `data:${this.mimeType};base64,${this.fileBase64}`
    },
    audioDataUrl() {
      if (this.fileStreamUrl) {
        return this.fileStreamUrl
      }
      if (!this.fileBase64) return ''
      return `data:${this.mimeType};base64,${this.fileBase64}`
    }
  },
  methods: {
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
.file-viewer-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.8);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
  padding: 40px;
  animation: fadeIn 0.2s ease;
}

@keyframes fadeIn {
  from { opacity: 0; }
  to { opacity: 1; }
}

.file-viewer-container {
  display: flex;
  flex-direction: column;
  max-width: 90vw;
  max-height: 90vh;
  background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
  border-radius: 20px;
  overflow: hidden;
  box-shadow: 0 20px 60px rgba(0, 0, 0, 0.5);
  animation: slideUp 0.3s ease;
}

@keyframes slideUp {
  from {
    opacity: 0;
    transform: translateY(30px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

.fv-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px 24px;
  background: rgba(15, 52, 96, 0.6);
  border-bottom: 1px solid rgba(255, 255, 255, 0.1);
}

.fv-title {
  display: flex;
  align-items: center;
  gap: 12px;
}

.fv-icon {
  font-size: 28px;
}

.fv-name {
  color: #fff;
  font-size: 18px;
  font-weight: 600;
}

.fv-actions {
  display: flex;
  align-items: center;
  gap: 16px;
}

.fv-path {
  color: rgba(255, 255, 255, 0.5);
  font-size: 13px;
  max-width: 400px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.fv-close-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 36px;
  height: 36px;
  border: none;
  border-radius: 10px;
  background: rgba(255, 255, 255, 0.1);
  color: #fff;
  font-size: 18px;
  cursor: pointer;
  transition: all 0.2s ease;
}

.fv-close-btn:hover {
  background: #e94560;
  transform: scale(1.05);
}

.fv-body {
  flex: 1;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  min-height: 200px;
}

.fv-loading {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  flex: 1;
  color: rgba(255, 255, 255, 0.6);
}

.loading-spinner {
  width: 48px;
  height: 48px;
  border: 4px solid rgba(255, 255, 255, 0.2);
  border-top-color: #e94560;
  border-radius: 50%;
  animation: spin 1s linear infinite;
  margin-bottom: 16px;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

.loading-text {
  font-size: 14px;
}

.fv-error {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  flex: 1;
  color: #dc3545;
  gap: 12px;
}

.error-icon {
  font-size: 56px;
}

.error-text {
  font-size: 16px;
}

.fv-content {
  flex: 1;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.text-viewer {
  flex: 1;
  overflow: auto;
  padding: 24px;
  background: rgba(0, 0, 0, 0.2);
}

.text-viewer pre {
  margin: 0;
  white-space: pre-wrap;
  word-wrap: break-word;
  color: #e0e0e0;
  font-family: 'Consolas', 'Monaco', 'Courier New', monospace;
  font-size: 14px;
  line-height: 1.6;
}

.image-viewer {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
  background: rgba(0, 0, 0, 0.3);
  overflow: auto;
}

.image-viewer img {
  max-width: 100%;
  max-height: 100%;
  object-fit: contain;
  border-radius: 12px;
  box-shadow: 0 10px 40px rgba(0, 0, 0, 0.3);
}

.video-viewer {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
  background: rgba(0, 0, 0, 0.4);
}

.video-player {
  max-width: 100%;
  max-height: 100%;
  border-radius: 12px;
  background: #000;
}

.audio-viewer {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
  background: rgba(0, 0, 0, 0.2);
}

.audio-container {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 24px;
  padding: 40px 60px;
  background: rgba(15, 52, 96, 0.5);
  border-radius: 20px;
}

.audio-icon {
  font-size: 64px;
}

.audio-player {
  width: 400px;
  height: 40px;
  border-radius: 20px;
  outline: none;
}

.audio-player::-webkit-media-controls-panel {
  background: linear-gradient(135deg, #e94560, #ff6b81);
  border-radius: 20px;
}

.unsupported-viewer {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 40px;
  color: rgba(255, 255, 255, 0.6);
  gap: 12px;
}

.unsupported-icon {
  font-size: 64px;
  opacity: 0.6;
}

.unsupported-text {
  font-size: 18px;
  font-weight: 500;
}

.unsupported-detail {
  font-size: 13px;
  color: rgba(255, 255, 255, 0.4);
}

.fv-footer {
  padding: 16px 24px;
  background: rgba(15, 52, 96, 0.6);
  border-top: 1px solid rgba(255, 255, 255, 0.1);
}

.fv-info {
  display: flex;
  flex-wrap: wrap;
  gap: 24px;
}

.fv-info-item {
  display: flex;
  align-items: center;
  gap: 8px;
}

.fv-info-label {
  color: rgba(255, 255, 255, 0.5);
  font-size: 13px;
}

.fv-info-value {
  color: #4ec9b0;
  font-size: 13px;
  font-weight: 500;
}

.text-viewer::-webkit-scrollbar,
.image-viewer::-webkit-scrollbar {
  width: 8px;
  height: 8px;
}

.text-viewer::-webkit-scrollbar-track,
.image-viewer::-webkit-scrollbar-track {
  background: rgba(0, 0, 0, 0.2);
  border-radius: 4px;
}

.text-viewer::-webkit-scrollbar-thumb,
.image-viewer::-webkit-scrollbar-thumb {
  background: rgba(255, 255, 255, 0.2);
  border-radius: 4px;
}

.text-viewer::-webkit-scrollbar-thumb:hover,
.image-viewer::-webkit-scrollbar-thumb:hover {
  background: rgba(255, 255, 255, 0.3);
}
</style>
