<template>
  <div class="profile-page">
    <Header />

    <div class="profile-content">
      <el-tabs v-model="activeTab" tab-position="left">
        <!-- 基本信息 -->
        <el-tab-pane label="基本信息" name="basic">
          <el-card shadow="hover">
            <template #header>
              <span>基本信息</span>
            </template>

            <el-form ref="profileFormRef" :model="profileForm" :rules="profileRules" label-width="100px"
              style="max-width: 500px">
              <el-form-item label="头像">
                <el-upload class="avatar-uploader" :show-file-list="false" :auto-upload="false"
                  :on-change="handleAvatarChange">
                  <el-avatar :size="80" :src="avatarUrl">
                    {{ userStore.userInfo?.username?.charAt(0) }}
                  </el-avatar>
                </el-upload>
              </el-form-item>

              <el-form-item label="用户名">
                <el-input :value="userStore.userInfo?.username" disabled />
              </el-form-item>

              <el-form-item label="昵称" prop="nickname">
                <el-input v-model="profileForm.nickname" placeholder="请输入昵称" />
              </el-form-item>

              <el-form-item label="手机号">
                <el-input :value="userStore.userInfo?.mobile" disabled />
              </el-form-item>

              <el-form-item label="邮箱" prop="email">
                <el-input v-model="profileForm.email" />
              </el-form-item>

              <el-form-item label="注册时间">
                <el-input :value="userStore.userInfo?.create_datetime" disabled />
              </el-form-item>

              <el-form-item>
                <el-button type="primary" :loading="saving" @click="handleSaveProfile">保存修改</el-button>
              </el-form-item>
            </el-form>
          </el-card>
        </el-tab-pane>

        <!-- 实名认证 -->
        <el-tab-pane label="实名认证" name="verify">
          <el-card shadow="hover">
            <template #header>
              <span>实名认证</span>
            </template>

            <!-- 加载态 -->
            <div v-if="realNameLoading" v-loading="realNameLoading" class="real-name-block"></div>

            <!-- 错误态 -->
            <el-alert v-else-if="realNameError" class="real-name-alert" type="error" title="实名认证状态加载失败"
              :description="realNameError" :closable="false" show-icon>
              <template #default>
                <el-button size="small" @click="loadRealNameStatus">重试</el-button>
              </template>
            </el-alert>

            <!-- 已通过 -->
            <el-result v-else-if="realNameInfo?.status === 1" icon="success" title="已完成实名认证"
              :sub-title="realNameInfo?.real_name ? `认证姓名：${realNameInfo.real_name}` : '您的账号已通过实名认证'" />

            <!-- 审核中（不可重复提交） -->
            <el-result v-else-if="realNameInfo?.status === 0" icon="info" title="实名认证审核中"
              sub-title="已提交，请等待管理员审核，审核期间不可重复提交">
              <template #extra>
                <span class="real-name-meta">提交时间：{{ realNameInfo?.update_datetime || '-' }}</span>
              </template>
            </el-result>

            <!-- 未提交 / 被驳回：显示原因并允许重新提交 -->
            <template v-else>
              <el-alert v-if="realNameInfo?.status === 2" class="real-name-alert" type="error" title="实名认证未通过"
                :description="realNameInfo?.reject_reason || '认证信息有误，请修改后重新提交'" :closable="false"
                show-icon />

              <el-form ref="verifyFormRef" :model="verifyForm" :rules="verifyRules" label-width="100px"
                style="max-width: 500px">
                <el-form-item label="真实姓名" prop="realName">
                  <el-input v-model="verifyForm.realName" placeholder="请输入真实姓名" />
                </el-form-item>

                <el-form-item label="身份证号" prop="idCard">
                  <el-input v-model="verifyForm.idCard" placeholder="请输入身份证号" />
                </el-form-item>

                <el-form-item>
                  <el-button type="primary" :loading="verifying" @click="handleVerify">提交认证</el-button>
                </el-form-item>
              </el-form>
            </template>
          </el-card>
        </el-tab-pane>

        <!-- 修改密码 -->
        <el-tab-pane label="修改密码" name="password">
          <el-card shadow="hover">
            <template #header>
              <span>修改密码</span>
            </template>

            <el-form ref="passwordFormRef" :model="passwordForm" :rules="passwordRules" label-width="100px"
              style="max-width: 500px">
              <el-form-item label="旧密码" prop="oldPassword">
                <el-input v-model="passwordForm.oldPassword" type="password" show-password />
              </el-form-item>

              <el-form-item label="新密码" prop="newPassword">
                <el-input v-model="passwordForm.newPassword" type="password" show-password />
              </el-form-item>

              <el-form-item label="确认密码" prop="confirmPassword">
                <el-input v-model="passwordForm.confirmPassword" type="password" show-password />
              </el-form-item>

              <el-form-item>
                <el-button type="primary" :loading="changingPassword" @click="handleChangePassword">
                  修改密码
                </el-button>
              </el-form-item>
            </el-form>
          </el-card>
        </el-tab-pane>
      </el-tabs>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { ElMessage, type FormInstance, type FormRules, type UploadFile } from 'element-plus'
import { useUserStore } from '@/store'
import { useAvatarUrl } from '@/composables/useAvatarUrl'
import Header from '@/components/Header.vue'
import {
  updateUserProfile,
  uploadAvatar,
  updatePassword,
  getRealNameStatus,
  submitRealName,
  type RealNameStatus,
} from '@/api/user'
import { isHandledError } from '@/api/request'

const userStore = useUserStore()
const activeTab = ref('basic')
/** 头像地址（需鉴权加载，失败时为空字符串，回退到首字母） */
const avatarUrl = useAvatarUrl(() => userStore.userInfo?.avatar)
const saving = ref(false)
const verifying = ref(false)
const changingPassword = ref(false)
/** 实名认证状态（后端 /user/real-name/status） */
const realNameInfo = ref<RealNameStatus | null>(null)
const realNameLoading = ref(false)
const realNameError = ref('')

const profileFormRef = ref<FormInstance>()
const verifyFormRef = ref<FormInstance>()
const passwordFormRef = ref<FormInstance>()

const profileForm = ref({
  nickname: userStore.userInfo?.nickname || '',
  email: userStore.userInfo?.email || '',
})

const verifyForm = ref({
  realName: '',
  idCard: '',
})

const passwordForm = ref({
  oldPassword: '',
  newPassword: '',
  confirmPassword: '',
})

const profileRules: FormRules = {
  nickname: [
    { required: true, message: '请输入昵称', trigger: 'blur' },
    { min: 2, max: 20, message: '昵称长度为 2-20 个字符', trigger: 'blur' },
  ],
}

const verifyRules: FormRules = {
  realName: [{ required: true, message: '请输入真实姓名', trigger: 'blur' }],
  idCard: [
    { required: true, message: '请输入身份证号', trigger: 'blur' },
    { pattern: /^\d{17}[\dXx]$/, message: '身份证号格式不正确', trigger: 'blur' },
  ],
}

/** 确认密码校验 */
const validateConfirmPassword = (_rule: unknown, value: string, callback: (error?: Error) => void) => {
  if (value !== passwordForm.value.newPassword) {
    callback(new Error('两次输入的密码不一致'))
  } else {
    callback()
  }
}

const passwordRules: FormRules = {
  oldPassword: [{ required: true, message: '请输入旧密码', trigger: 'blur' }],
  newPassword: [
    { required: true, message: '请输入新密码', trigger: 'blur' },
    { min: 6, max: 20, message: '密码长度为 6-20 个字符', trigger: 'blur' },
  ],
  confirmPassword: [
    { required: true, message: '请确认密码', trigger: 'blur' },
    { validator: validateConfirmPassword, trigger: 'blur' },
  ],
}

/** 保存基本信息 */
async function handleSaveProfile() {
  const valid = await profileFormRef.value?.validate().catch(() => false)
  if (!valid) return

  saving.value = true
  try {
    await updateUserProfile({
      nickname: profileForm.value.nickname.trim(),
      email: profileForm.value.email.trim(),
    })
    ElMessage.success('保存成功')
    userStore.fetchUserInfo()
  } catch {
    // 错误已在拦截器中处理
  } finally {
    saving.value = false
  }
}

/** 上传头像 */
async function handleAvatarChange(file: UploadFile) {
  if (!file.raw) return

  try {
    await uploadAvatar(file.raw)
    ElMessage.success('头像更新成功')
    userStore.fetchUserInfo()
  } catch {
    // 错误已在拦截器中处理
  }
}

/** 从错误响应中提取后端原因 */
function extractReason(error: unknown): string {
  const body = (error as { response?: { data?: unknown } })?.response?.data
  if (typeof body === 'string' && body.trim()) return body.trim()
  if (body && typeof body === 'object') {
    const obj = body as Record<string, unknown>
    for (const key of ['message', 'msg', 'detail', 'error']) {
      const value = obj[key]
      if (typeof value === 'string' && value.trim()) return value.trim()
    }
  }
  return ''
}

/** 加载实名认证状态（真实状态来自 /user/real-name/status，而非 /auth/me） */
async function loadRealNameStatus() {
  realNameLoading.value = true
  realNameError.value = ''
  try {
    realNameInfo.value = await getRealNameStatus()
  } catch (error) {
    const reason = extractReason(error)
    realNameError.value = reason ? `无法获取实名认证状态：${reason}` : '无法获取实名认证状态，请稍后重试'
    // 拦截器已提示过的错误不再重复弹窗（错误详情仍写入 el-alert）
    if (!isHandledError(error)) {
      ElMessage.error(realNameError.value)
    }
    realNameInfo.value = null
  } finally {
    realNameLoading.value = false
  }
}

/** 提交实名认证 */
async function handleVerify() {
  const valid = await verifyFormRef.value?.validate().catch(() => false)
  if (!valid) return

  verifying.value = true
  try {
    await submitRealName({
      real_name: verifyForm.value.realName.trim(),
      id_card: verifyForm.value.idCard.trim(),
    })
    ElMessage.success('认证提交成功，请等待审核')
    verifyForm.value = { realName: '', idCard: '' }
    await loadRealNameStatus()
  } catch (error) {
    const status = (error as { response?: { status?: number } })?.response?.status
    if (status === 409) {
      // 409 也会被拦截器提示一次，这里只在未被全局提示时补弹
      if (!isHandledError(error)) {
        ElMessage.warning('已提交或已通过实名认证，请勿重复提交')
      }
      await loadRealNameStatus()
    } else {
      const reason = extractReason(error)
      if (!isHandledError(error)) {
        ElMessage.error(`认证提交失败：${reason || '请稍后重试'}`)
      }
    }
  } finally {
    verifying.value = false
  }
}

/** 修改密码 */
async function handleChangePassword() {
  const valid = await passwordFormRef.value?.validate().catch(() => false)
  if (!valid) return

  changingPassword.value = true
  try {
    await updatePassword(passwordForm.value.oldPassword, passwordForm.value.newPassword)
    ElMessage.success('密码修改成功')
    passwordForm.value = { oldPassword: '', newPassword: '', confirmPassword: '' }
  } catch {
    // 错误已在拦截器中处理
  } finally {
    changingPassword.value = false
  }
}

onMounted(async () => {
  await userStore.fetchUserInfo()
  profileForm.value = {
    nickname: userStore.userInfo?.nickname || '',
    email: userStore.userInfo?.email || '',
  }
  await loadRealNameStatus()
})
</script>

<style lang="scss" scoped>
.profile-page {
  min-height: 100vh;
  background: var(--bg-color);
  transition: background-color 0.3s;
}

.profile-content {
  max-width: 1000px;
  margin: 0 auto;
  padding: 24px;

  :deep(.el-card) {
    border-radius: 12px;
  }
}

.avatar-uploader {
  cursor: pointer;
}

.real-name-block {
  min-height: 160px;
}

.real-name-alert {
  margin-bottom: 16px;
}

.real-name-meta {
  font-size: 13px;
  color: var(--text-secondary);
}
</style>
