<template>
  <div class="model-status">
    <el-tooltip :content="statusText" placement="bottom">
      <div class="status-indicator" :class="statusClass" @click="checkStatus">
        <el-icon :size="14">
          <Loading v-if="loading" />
          <CircleCheck v-else-if="modelLoaded" />
          <CircleClose v-else />
        </el-icon>
        <span class="status-text">VoxCPM2</span>
      </div>
    </el-tooltip>
    <el-button
      v-if="!modelLoaded && !loading"
      size="small"
      type="primary"
      link
      @click="handleWarmup"
    >
      预热
    </el-button>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { Loading, CircleCheck, CircleClose } from '@element-plus/icons-vue'

/** 模型状态接口返回 */
interface ModelStatusResponse {
  loaded?: boolean
  loading?: boolean
  error?: string | null
}

/** 模型预热接口返回 */
interface WarmupResponse {
  status?: string
  message?: string
}

const modelLoaded = ref(false)
const loading = ref(false)

const statusText = computed(() => {
  if (loading.value) return '模型加载中...'
  if (modelLoaded.value) return 'VoxCPM2 模型已加载'
  return 'VoxCPM2 模型未加载，点击预热'
})

const statusClass = computed(() => {
  if (loading.value) return 'status-loading'
  if (modelLoaded.value) return 'status-loaded'
  return 'status-unloaded'
})

async function checkStatus() {
  try {
    const res = await fetch('/api/model/status')
    const data = (await res.json()) as ModelStatusResponse
    modelLoaded.value = data.loaded || false
  } catch {
    // 忽略错误
  }
}

async function handleWarmup() {
  loading.value = true
  try {
    const res = await fetch('/api/model/warmup', { method: 'POST' })
    const data = (await res.json()) as WarmupResponse
    if (data.status === 'already_loaded') {
      modelLoaded.value = true
      ElMessage.success('模型已加载')
    } else {
      // 后台加载中，轮询确认状态
      ElMessage.info(data.message || '模型加载中，请稍候...')
      await pollModelStatus()
    }
  } catch {
    // 这里是裸 fetch，不经过 axios 拦截器，没有全局提示，必须自己提示
    ElMessage.error('模型预热请求失败')
  } finally {
    loading.value = false
  }
}

/** 轮询模型状态直到加载完成或超时 */
async function pollModelStatus(maxRetries = 30, interval = 3000) {
  for (let i = 0; i < maxRetries; i++) {
    await new Promise((resolve) => setTimeout(resolve, interval))
    try {
      const res = await fetch('/api/model/status')
      const data = (await res.json()) as ModelStatusResponse
      if (data.loaded) {
        modelLoaded.value = true
        ElMessage.success('模型加载完成')
        return
      }
      if (data.error) {
        modelLoaded.value = false
        ElMessage.error(`模型加载失败: ${data.error}`)
        return
      }
    } catch {
      // 继续重试
    }
  }
  // 超时后刷新一次最终状态
  await checkStatus()
  if (!modelLoaded.value) {
    ElMessage.warning('模型加载超时，请稍后刷新页面查看状态')
  }
}

onMounted(() => {
  checkStatus()
})
</script>

<style lang="scss" scoped>
.model-status {
  display: flex;
  align-items: center;
  gap: 8px;
}

.status-indicator {
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 4px 8px;
  border-radius: 4px;
  cursor: pointer;
  font-size: 12px;
  transition: all 0.3s;
}

.status-loaded {
  color: var(--el-color-success);
  background: var(--el-color-success-light-9);
}

.status-unloaded {
  color: var(--el-color-danger);
  background: var(--el-color-danger-light-9);
}

.status-loading {
  color: var(--el-color-warning);
  background: var(--el-color-warning-light-9);
}

.status-text {
  font-weight: 500;
}
</style>
