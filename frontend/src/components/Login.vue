<template>
  <div class="form-container">
    <div class="form-box">
      <h2 class="form-title">SSH 通讯工具</h2>
      
      <div v-if="error" class="error-message">{{ error }}</div>
      <div v-if="success" class="success-message">{{ success }}</div>
      
      <form @submit.prevent="handleLogin">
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
        
        <button type="submit" class="btn btn-primary" :disabled="loading">
          <span v-if="loading" class="loading"></span>
          <span v-else>登录</span>
        </button>
      </form>
      
      <div class="link">
        还没有账户？<router-link to="/register">立即注册</router-link>
      </div>
    </div>
  </div>
</template>

<script>
import axios from 'axios'

export default {
  name: 'Login',
  data() {
    return {
      username: '',
      password: '',
      error: '',
      success: '',
      loading: false
    }
  },
  created() {
    if (this.$route.query.registered === 'success') {
      this.success = '注册成功，请登录'
    }
  },
  methods: {
    async handleLogin() {
      this.error = ''
      this.success = ''
      this.loading = true
      
      try {
        const response = await axios.post('/api/login', {
          username: this.username,
          password: this.password
        })
        
        localStorage.setItem('token', response.data.access_token)
        localStorage.setItem('username', response.data.username)
        
        this.$router.push('/ssh')
      } catch (error) {
        if (error.response && error.response.data) {
          this.error = error.response.data.msg || '登录失败'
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
