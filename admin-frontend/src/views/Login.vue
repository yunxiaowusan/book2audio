<template>
  <div class="login-page">
    <div class="login-container">
      <div class="login-card">
        <div class="login-header">
          <el-icon :size="48" color="#409eff"><Setting /></el-icon>
          <h2>小说朗读 - 后台管理</h2>
        </div>

        <el-form ref="formRef" :model="form" :rules="rules" label-width="0" @submit.prevent="handleLogin">
          <el-form-item prop="username">
            <el-input
              v-model="form.username"
              placeholder="管理员账号"
              prefix-icon="User"
              size="large"
            />
          </el-form-item>

          <el-form-item prop="password">
            <el-input
              v-model="form.password"
              type="password"
              placeholder="密码"
              prefix-icon="Lock"
              size="large"
              show-password
              @keyup.enter="handleLogin"
            />
          </el-form-item>

          <el-form-item>
            <div class="login-options">
              <el-checkbox v-model="form.remember">记住账号</el-checkbox>
            </div>
          </el-form-item>

          <el-form-item>
            <el-button
              type="primary"
              size="large"
              :loading="loading"
              style="width: 100%"
              @click="handleLogin"
            >
              登录
            </el-button>
          </el-form-item>
        </el-form>
      </div>

      <div class="login-footer">
        <span>小说朗读系统管理后台 v1.0</span>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { useUserStore } from '@/store'

const router = useRouter()
const route = useRoute()
const userStore = useUserStore()

const formRef = ref<FormInstance>()
const loading = ref(false)

const form = ref({
  username: '',
  password: '',
  remember: false
})

const rules: FormRules = {
  username: [{ required: true, message: '请输入管理员账号', trigger: 'blur' }],
  password: [
    { required: true, message: '请输入密码', trigger: 'blur' },
    { min: 6, message: '密码长度不少于6位', trigger: 'blur' }
  ]
}

/**
 * 校验登录后的跳转地址
 *
 * 只允许站内相对路径：以单个 "/" 开头。
 * 拒绝 "//evil.com"（协议相对 URL）与 "http://evil.com" 等外站地址。
 */
function safeRedirect(target: unknown): string {
  if (typeof target !== 'string') return '/dashboard'
  const value = target.trim()
  if (!value.startsWith('/') || value.startsWith('//')) return '/dashboard'
  return value
}

/** 登录处理 */
async function handleLogin() {
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return

  loading.value = true
  try {
    await userStore.login(form.value.username, form.value.password, form.value.remember)
    ElMessage.success('登录成功')
    router.push(safeRedirect(route.query.redirect))
  } catch {
    // 错误已在拦截器中处理
  } finally {
    loading.value = false
  }
}

/** 初始化：读取记住的用户名 */
onMounted(() => {
  const remembered = localStorage.getItem('admin_remember_user')
  if (remembered) {
    form.value.username = remembered
    form.value.remember = true
  }
})
</script>

<style lang="scss" scoped>
.login-page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--login-bg-gradient);
  position: relative;
  overflow: hidden;

  &::before {
    content: '';
    position: absolute;
    width: 600px;
    height: 600px;
    background: var(--login-overlay);
    border-radius: 50%;
    top: -200px;
    right: -100px;
  }

  &::after {
    content: '';
    position: absolute;
    width: 400px;
    height: 400px;
    background: var(--login-overlay-soft);
    border-radius: 50%;
    bottom: -100px;
    left: -100px;
  }
}

.login-container {
  width: 100%;
  max-width: 420px;
  padding: 24px;
  position: relative;
  z-index: 1;
}

.login-card {
  background: var(--card-bg);
  border-radius: 16px;
  padding: 48px 40px;
  box-shadow: var(--login-card-shadow);
}

.login-header {
  text-align: center;
  margin-bottom: 32px;

  h2 {
    margin-top: 12px;
    font-size: 22px;
    font-weight: 600;
    color: var(--text-primary);
  }
}

.login-options {
  display: flex;
  justify-content: space-between;
  align-items: center;
  width: 100%;
}

.login-footer {
  text-align: center;
  margin-top: 24px;
  color: var(--text-on-gradient);
  font-size: 13px;
}
</style>
