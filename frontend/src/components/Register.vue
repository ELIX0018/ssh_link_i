<template>
  <div class="form-container">
    <div class="form-box">
      <h2 class="form-title">注册账户</h2>
      
      <div v-if="error" class="error-message">{{ error }}</div>
      
      <form @submit.prevent="handleRegister">
        <div class="form-group">
          <label>用户名</label>
          <input 
            type="text" 
            v-model="username" 
            placeholder="请输入用户名"
            required
          />
        </div>
        
        <div class="form-group">
          <label>密码</label>
          <input 
            type="password" 
            v-model="password" 
            placeholder="请输入密码"
            required
          />
        </div>
        
        <div class="form-group">
          <label>确认密码</label>
          <input 
            type="password" 
            v-model="confirmPassword" 
            placeholder="请再次输入密码"
            required
          />
        </div>
        
        <button type="submit" class="btn btn-primary" :disabled="loading">
          <span v-if="loading" class="loading"></span>
          <span v-else>注册</span>
        </button>
      </form>
      
      <div class="link">
        已有账户？<router-link to="/login">立即登录</router-link>
      </div>
    </div>
  </div>
</template>

<script>
import axios from 'axios'

export default {
  name: 'Register',
  data() {
    return {
      username: '',
      password: '',
      confirmPassword: '',
      error: '',
      loading: false
    }
  },
  methods: {
    async handleRegister() {
      this.error = ''
      
      if (this.password !== this.confirmPassword) {
        this.error = '两次输入的密码不一致'
        return
      }
      
      if (this.password.length < 6) {
        this.error = '密码长度至少为6位'
        return
      }
      
      this.loading = true
      
      try {
        await axios.post('/api/register', {
          username: this.username,
          password: this.password
        })
        
        this.$router.push({ path: '/login', query: { registered: 'success' } })
      } catch (error) {
        if (error.response && error.response.data) {
          this.error = error.response.data.msg || '注册失败'
        } else {
          this.error = '网络错误，请重试'
        }
      } finally {
        this.loading = false
      }
    }
  }
}
</script>
