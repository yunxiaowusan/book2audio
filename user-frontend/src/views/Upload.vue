<template>
  <div class="upload-page">
    <Header />

    <div class="upload-content">
      <el-card shadow="hover">
        <template #header>
          <span>上传小说</span>
        </template>

        <el-upload ref="uploadRef" class="upload-area" drag :auto-upload="false" :limit="1" accept=".txt"
          :on-change="handleFileChange" :on-exceed="handleExceed" :on-remove="handleRemove">
          <el-icon class="el-icon--upload" :size="64"><UploadFilled /></el-icon>
          <div class="el-upload__text">
            将文件拖到此处，或<em>点击上传</em>
          </div>
          <template #tip>
            <div class="el-upload__tip">
              仅支持 TXT 格式文件，文件大小不超过 100MB
            </div>
          </template>
        </el-upload>

        <!-- 已选文件 -->
        <div v-if="selectedFile" class="selected-file">
          <el-icon><Document /></el-icon>
          <span class="selected-file-name">{{ selectedFile.name }}</span>
          <span class="selected-file-size">{{ formatSize(selectedFile.size) }}</span>
          <el-button text type="danger" size="small" :disabled="uploading" @click="clearSelectedFile">
            移除
          </el-button>
        </div>

        <!-- 上传进度 -->
        <div v-if="uploading" class="upload-progress">
          <el-progress :percentage="progress" :status="progress === 100 ? 'success' : undefined" />
          <p>{{ progressText }}</p>
        </div>

        <div class="upload-actions">
          <el-button type="primary" size="large" :loading="uploading" :disabled="!selectedFile"
            @click="handleUpload">
            开始上传
          </el-button>
        </div>
      </el-card>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, type UploadFile, type UploadInstance } from 'element-plus'
import Header from '@/components/Header.vue'
import { uploadNovel } from '@/api/novel'
import { isHandledError } from '@/api/request'

const router = useRouter()
const uploadRef = ref<UploadInstance>()
const selectedFile = ref<File | null>(null)
const uploading = ref(false)
const progress = ref(0)
const progressText = ref('')

/** 后端单文件上限（backend/routers/upload.py MAX_FILE_SIZE = 100MB） */
const MAX_FILE_SIZE_MB = 100

/** 文件选择 */
function handleFileChange(file: UploadFile) {
  if (file.raw) {
    const isTxt = file.raw.name.toLowerCase().endsWith('.txt')
    const isLtLimit = file.raw.size / 1024 / 1024 < MAX_FILE_SIZE_MB

    if (!isTxt) {
      ElMessage.error('仅支持 TXT 格式文件')
      uploadRef.value?.clearFiles()
      selectedFile.value = null
      return
    }

    if (!isLtLimit) {
      ElMessage.error(`文件大小不能超过 ${MAX_FILE_SIZE_MB}MB`)
      uploadRef.value?.clearFiles()
      selectedFile.value = null
      return
    }

    selectedFile.value = file.raw
  }
}

/** 文件超出限制 */
function handleExceed() {
  ElMessage.warning('只能上传一个文件，请先删除已选文件')
}

/** 上传响应结构 */
interface UploadResponse {
  id: string
  title: string
  status: string
  total_chapters: number
}

/**
 * 解析上传响应（兼容裸对象与 { data: {...} } 包络）
 * 返回 null 表示响应结构异常，由调用方提示重试
 */
function parseUploadResponse(res: unknown): UploadResponse | null {
  const payload =
    res && typeof res === 'object' && !Array.isArray(res) && 'data' in res
      ? (res as { data: unknown }).data
      : res

  if (!payload || typeof payload !== 'object') return null
  const raw = payload as Record<string, unknown>
  if (typeof raw.id !== 'string' || !raw.id) return null

  return {
    id: raw.id,
    title: typeof raw.title === 'string' ? raw.title : '',
    status: typeof raw.status === 'string' ? raw.status : '',
    total_chapters: typeof raw.total_chapters === 'number' ? raw.total_chapters : 0,
  }
}

/** 移除文件（el-upload 列表移除回调） */
function handleRemove() {
  selectedFile.value = null
  progress.value = 0
  progressText.value = ''
}

/** 清空已选文件（含上传组件内的文件列表） */
function clearSelectedFile() {
  handleRemove()
  uploadRef.value?.clearFiles()
}

/** 格式化文件大小 */
function formatSize(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes <= 0) return '0 B'
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`
}

/** 上传文件 */
async function handleUpload() {
  if (!selectedFile.value) {
    ElMessage.warning('请先选择文件')
    return
  }

  uploading.value = true
  progress.value = 0
  progressText.value = '正在上传...'

  try {
    const res = await uploadNovel(selectedFile.value, (percent) => {
      progress.value = percent
      if (percent === 100) {
        progressText.value = '上传完成，正在处理...'
      }
    })

    const uploaded = parseUploadResponse(res)
    if (!uploaded) {
      progressText.value = '上传失败'
      ElMessage.error('上传响应异常，请重试')
      return
    }

    ElMessage.success('上传成功')
    router.push(`/synthesis/${uploaded.id}`)
  } catch (error) {
    progressText.value = '上传失败'
    // 拦截器已提示过的错误不再重复弹窗
    if (!isHandledError(error)) {
      ElMessage.error('上传失败，请重试')
    }
  } finally {
    uploading.value = false
  }
}
</script>

<style lang="scss" scoped>
.upload-page {
  min-height: 100vh;
  background: var(--bg-color, #f5f7fa);
  transition: background-color 0.3s;
}

.upload-content {
  max-width: 600px;
  margin: 0 auto;
  padding: 24px;
}

.upload-area {
  width: 100%;
}

.selected-file {
  margin-top: 16px;
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  border: 1px solid var(--border-color);
  border-radius: 8px;
  background: var(--el-fill-color-lighter, #fafafa);
  color: var(--text-regular, #606266);
  font-size: 14px;
}

.selected-file-name {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: var(--text-primary, #303133);
}

.selected-file-size {
  color: var(--text-secondary, #909399);
  font-size: 13px;
}

.upload-progress {
  margin-top: 24px;
  text-align: center;

  p {
    margin-top: 8px;
    color: var(--text-regular, #666);
    font-size: 14px;
  }
}

.upload-actions {
  margin-top: 24px;
  text-align: center;
}
</style>
