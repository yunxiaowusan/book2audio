<template>
  <div class="login-page">
    <div class="login-container">
      <div class="login-card">
        <h2 class="login-title">登录</h2>

        <!-- 登录方式切换 -->
        <el-tabs v-model="loginType" class="login-tabs">
          <el-tab-pane label="手机登录" name="phone" />
          <el-tab-pane label="邮箱登录" name="email" />
        </el-tabs>

        <!-- 手机验证码登录 -->
        <el-form v-if="loginType === 'phone'" ref="phoneFormRef" :model="phoneForm" :rules="phoneRules"
          label-width="0" @submit.prevent="handlePhoneLogin">
          <el-form-item prop="phone">
            <el-input v-model="phoneForm.phone" placeholder="手机号" prefix-icon="Iphone" size="large" />
          </el-form-item>
          <el-form-item prop="code">
            <div class="code-input">
              <el-input v-model="phoneForm.code" placeholder="验证码" prefix-icon="Message" size="large" />
              <el-button size="large" :disabled="countdown > 0" @click="handleSendCode">
                {{ countdown > 0 ? `${countdown}s` : '发送验证码' }}
              </el-button>
            </div>
          </el-form-item>
          <el-form-item>
            <el-button type="primary" size="large" :loading="loading" style="width: 100%"
              @click="handlePhoneLogin">
              登录
            </el-button>
          </el-form-item>
        </el-form>

        <!-- 邮箱登录 -->
        <el-form v-if="loginType === 'email'" ref="emailFormRef" :model="emailForm" :rules="emailRules"
          label-width="0" @submit.prevent="handleEmailLogin">
          <el-form-item prop="email">
            <el-input v-model="emailForm.email" placeholder="邮箱地址" prefix-icon="Message" size="large" />
          </el-form-item>
          <el-form-item prop="code">
            <div class="code-input">
              <el-input v-model="emailForm.code" placeholder="验证码" prefix-icon="Message" size="large" />
              <el-button size="large" :disabled="emailCountdown > 0" @click="handleSendEmailCode">
                {{ emailCountdown > 0 ? `${emailCountdown}s` : '发送验证码' }}
              </el-button>
            </div>
          </el-form-item>
          <el-form-item>
            <el-button type="primary" size="large" :loading="loading" style="width: 100%"
              @click="handleEmailLogin">
              登录
            </el-button>
          </el-form-item>
        </el-form>

        <div class="login-footer">
          <span>还没有账号？</span>
          <el-link type="primary" @click="$router.push('/register')">立即注册</el-link>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onUnmounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { useUserStore } from '@/store'
import { sendSmsCode, sendEmailCode } from '@/api/auth'

const router = useRouter()
const route = useRoute()
const userStore = useUserStore()

const loginType = ref('phone')
const loading = ref(false)
const countdown = ref(0)
const emailCountdown = ref(0)
let countdownTimer: ReturnType<typeof setInterval> | null = null
let emailCountdownTimer: ReturnType<typeof setInterval> | null = null

const phoneFormRef = ref<FormInstance>()
const emailFormRef = ref<FormInstance>()

const phoneForm = ref({ phone: '', code: '' })
const emailForm = ref({ email: '', code: '' })

const phoneRules: FormRules = {
  phone: [
    { required: true, message: '请输入手机号', trigger: 'blur' },
    { pattern: /^1[3-9]\d{9}$/, message: '手机号格式不正确', trigger: 'blur' },
  ],
  code: [{ required: true, message: '请输入验证码', trigger: 'blur' }],
}

const emailRules: FormRules = {
  email: [
    { required: true, message: '请输入邮箱', trigger: 'blur' },
    { type: 'email', message: '邮箱格式不正确', trigger: 'blur' },
  ],
  code: [{ required: true, message: '请输入验证码', trigger: 'blur' }],
}

/** 手机验证码登录 */
async function handlePhoneLogin() {
  const valid = await phoneFormRef.value?.validate().catch(() => false)
  if (!valid) return

  loading.value = true
  try {
    await userStore.loginByPhone(phoneForm.value.phone, phoneForm.value.code)
    ElMessage.success('登录成功')
    router.push((route.query.redirect as string) || '/dashboard')
  } catch {
    // 错误已在拦截器中处理
  } finally {
    loading.value = false
  }
}

/** 邮箱验证码登录 */
async function handleEmailLogin() {
  const valid = await emailFormRef.value?.validate().catch(() => false)
  if (!valid) return

  loading.value = true
  try {
    await userStore.loginByEmail(emailForm.value.email, emailForm.value.code)
    ElMessage.success('登录成功')
    router.push((route.query.redirect as string) || '/dashboard')
  } catch {
    // 错误已在拦截器中处理
  } finally {
    loading.value = false
  }
}

/** 发送手机验证码 */
async function handleSendCode() {
  const valid = await phoneFormRef.value?.validateField('phone').catch(() => false)
  if (!valid) return

  try {
    await sendSmsCode(phoneForm.value.phone)
    ElMessage.success('验证码已发送')
    countdown.value = 60
    countdownTimer = setInterval(() => {
      countdown.value--
      if (countdown.value <= 0 && countdownTimer) {
        clearInterval(countdownTimer)
        countdownTimer = null
      }
    }, 1000)
  } catch {
    // 错误已在拦截器中处理
  }
}

/** 发送邮箱验证码 */
async function handleSendEmailCode() {
  const valid = await emailFormRef.value?.validateField('email').catch(() => false)
  if (!valid) return

  try {
    await sendEmailCode(emailForm.value.email)
    ElMessage.success('验证码已发送')
    emailCountdown.value = 60
    emailCountdownTimer = setInterval(() => {
      emailCountdown.value--
      if (emailCountdown.value <= 0 && emailCountdownTimer) {
        clearInterval(emailCountdownTimer)
        emailCountdownTimer = null
      }
    }, 1000)
  } catch {
    // 错误已在拦截器中处理
  }
}

onUnmounted(() => {
  if (countdownTimer) {
    clearInterval(countdownTimer)
  }
  if (emailCountdownTimer) {
    clearInterval(emailCountdownTimer)
  }
})
</script>

<style lang="scss" scoped>
.login-page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, var(--gradient-start) 0%, var(--gradient-end) 100%);
}

.login-container {
  width: 100%;
  max-width: 420px;
  padding: 24px;
}

.login-card {
  background: var(--bg-card);
  border-radius: 12px;
  padding: 40px;
  box-shadow: 0 20px 60px rgba(0, 0, 0, 0.2);
}

.login-title {
  text-align: center;
  font-size: 28px;
  font-weight: 600;
  margin-bottom: 24px;
  color: var(--text-primary);
}

.login-tabs {
  margin-bottom: 24px;
}

.code-input {
  display: flex;
  gap: 12px;
  width: 100%;

  .el-input {
    flex: 1;
  }
}

.login-footer {
  text-align: center;
  margin-top: 16px;
  color: var(--text-secondary);
}
</style>
