<template>
  <div class="page-container">
    <!-- 搜索栏 -->
    <div class="search-bar">
      <el-input
        v-model="searchForm.keyword"
        placeholder="搜索音色名称"
        prefix-icon="Search"
        clearable
        style="width: 200px"
        @clear="loadVoices"
        @keyup.enter="loadVoices"
      />
      <el-select v-model="searchForm.is_available" placeholder="状态" clearable style="width: 120px" @change="loadVoices">
        <el-option label="启用" :value="true" />
        <el-option label="禁用" :value="false" />
      </el-select>
      <el-select v-model="searchForm.voice_type" placeholder="类型" clearable style="width: 120px" @change="loadVoices">
        <el-option label="系统预设" value="system" />
        <el-option label="克隆音色" value="clone" />
        <el-option label="自定义" value="custom" />
      </el-select>
      <el-button type="primary" @click="loadVoices">
        <el-icon><Search /></el-icon>查询
      </el-button>
      <el-button @click="resetSearch">
        <el-icon><Refresh /></el-icon>重置
      </el-button>
    </div>

    <!-- 统计信息 -->
    <el-row :gutter="16" style="margin-bottom: 16px">
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card stat-card-primary">
          <div class="stat-icon"><el-icon :size="24"><Microphone /></el-icon></div>
          <div class="stat-content">
            <span class="stat-value">{{ voiceStats.total || 0 }}</span>
            <span class="stat-label">总音色数</span>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card stat-card-success">
          <div class="stat-icon"><el-icon :size="24"><CircleCheck /></el-icon></div>
          <div class="stat-content">
            <span class="stat-value">{{ voiceStats.available || 0 }}</span>
            <span class="stat-label">启用数</span>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card stat-card-warning">
          <div class="stat-icon"><el-icon :size="24"><Male /></el-icon></div>
          <div class="stat-content">
            <span class="stat-value">{{ voiceStats.male || 0 }}</span>
            <span class="stat-label">男声音色</span>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card stat-card-danger">
          <div class="stat-icon"><el-icon :size="24"><Female /></el-icon></div>
          <div class="stat-content">
            <span class="stat-value">{{ voiceStats.female || 0 }}</span>
            <span class="stat-label">女声音色</span>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 操作栏 -->
    <div class="page-header">
      <span class="page-title">音色列表</span>
      <el-button type="primary" @click="handleAdd">
        <el-icon><Plus /></el-icon>新增音色
      </el-button>
    </div>

    <!-- 音色表格 -->
    <el-table :data="voices" style="width: 100%" v-loading="loading" border stripe row-key="id">
      <el-table-column prop="voice_id" label="音色ID" width="180" show-overflow-tooltip />
      <el-table-column prop="name" label="音色名称" width="150" />
      <el-table-column prop="description" label="描述" min-width="200" show-overflow-tooltip />
      <el-table-column prop="voice_type" label="类型" width="100" align="center">
        <template #default="{ row }">
          <el-tag :type="getVoiceTypeTag(row.voice_type)" size="small">
            {{ getVoiceTypeText(row.voice_type) }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="gender" label="性别" width="80" align="center">
        <template #default="{ row }">
          <el-tag :type="getGenderType(row.gender)" size="small">
            {{ getGenderText(row.gender) }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="is_available" label="状态" width="100" align="center">
        <template #default="{ row }">
          <el-switch
            v-model="row.is_available"
            @change="handleToggleStatus(row)"
          />
        </template>
      </el-table-column>
      <el-table-column label="操作" width="200" align="center" fixed="right">
        <template #default="{ row }">
          <el-button text type="primary" size="small" @click="handlePreview(row)">试听</el-button>
          <el-button text type="warning" size="small" @click="handleEdit(row)">编辑</el-button>
          <el-popconfirm title="确定删除该音色吗？" @confirm="handleDelete(row)">
            <template #reference>
              <el-button text type="danger" size="small">删除</el-button>
            </template>
          </el-popconfirm>
        </template>
      </el-table-column>
      <template #empty>
        <el-empty description="暂无音色数据" :image-size="80" />
      </template>
    </el-table>

    <!-- 分页 -->
    <div style="margin-top: 16px; display: flex; justify-content: flex-end">
      <el-pagination
        v-model:current-page="currentPage"
        v-model:page-size="pageSize"
        :total="total"
        :page-sizes="[10, 20, 50, 100]"
        layout="total, sizes, prev, pager, next"
        @size-change="loadVoices"
        @current-change="loadVoices"
      />
    </div>

    <!-- 新增/编辑弹窗 -->
    <el-dialog v-model="showDialog" :title="isEdit ? '编辑音色' : '新增音色'" width="520px" destroy-on-close>
      <el-form ref="formRef" :model="form" :rules="rules" label-width="80px">
        <el-form-item label="音色ID" prop="voice_id">
          <el-input v-model="form.voice_id" placeholder="唯一标识，如 system_female_01" :disabled="isEdit" />
        </el-form-item>
        <el-form-item label="名称" prop="name">
          <el-input v-model="form.name" placeholder="音色名称" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="form.description" type="textarea" :rows="3" placeholder="音色描述" />
        </el-form-item>
        <el-form-item label="类型" prop="voice_type">
          <el-select v-model="form.voice_type" placeholder="选择类型">
            <el-option label="系统预设" value="system" />
            <el-option label="克隆音色" value="clone" />
            <el-option label="自定义" value="custom" />
          </el-select>
        </el-form-item>
        <el-form-item label="性别" prop="gender">
          <el-radio-group v-model="form.gender">
            <el-radio :value="1">男</el-radio>
            <el-radio :value="0">女</el-radio>
            <el-radio :value="2">未知</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="标签">
          <el-input v-model="form.tagsStr" placeholder="多个标签用逗号分隔" />
        </el-form-item>
        <el-form-item label="启用">
          <el-switch v-model="form.is_available" />
        </el-form-item>
      </el-form>
      <template #footer>
        <div class="dialog-footer">
          <el-button @click="showDialog = false">取消</el-button>
          <el-button type="primary" :loading="submitting" @click="handleSubmit">确定</el-button>
        </div>
      </template>
    </el-dialog>

    <!-- 音频播放器 -->
    <audio ref="audioPlayer" style="display: none" />
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import {
  getVoices, toggleVoiceStatus, getVoiceStatistics, previewVoice,
  createVoice, updateVoice, deleteVoice,
} from '@/api/business'
import { isHandledError } from '@/api/request'

const voices = ref<any[]>([])
const loading = ref(false)
const currentPage = ref(1)
// 与后端 CustomPagination 默认值保持一致（10）
const pageSize = ref(10)
const total = ref(0)
const voiceStats = ref<Record<string, any>>({})
const audioPlayer = ref<HTMLAudioElement>()
const currentPlayingId = ref<string | null>(null)

const showDialog = ref(false)
const isEdit = ref(false)
const editId = ref<string | null>(null)
const submitting = ref(false)
const formRef = ref<FormInstance>()

const searchForm = reactive({ keyword: '', is_available: undefined as boolean | undefined, voice_type: '' })

const form = reactive({
  voice_id: '',
  name: '',
  description: '',
  voice_type: 'system',
  gender: 2,
  tagsStr: '',
  is_available: true,
})

const rules: FormRules = {
  voice_id: [{ required: true, message: '请输入音色ID', trigger: 'blur' }],
  name: [{ required: true, message: '请输入音色名称', trigger: 'blur' }],
  voice_type: [{ required: true, message: '请选择类型', trigger: 'change' }],
}

/** 获取音色类型标签样式 */
function getVoiceTypeTag(type: string) {
  if (type === 'system') return 'primary'
  if (type === 'clone') return 'success'
  return 'info'
}

/** 获取音色类型文本 */
function getVoiceTypeText(type: string) {
  if (type === 'system') return '系统'
  if (type === 'clone') return '克隆'
  if (type === 'custom') return '自定义'
  return type || '未知'
}

/** 获取性别类型样式 */
function getGenderType(gender: number | string) {
  if (gender === 1 || gender === 'male') return ''
  if (gender === 0 || gender === 'female') return 'danger'
  return 'info'
}

/** 获取性别文本 */
function getGenderText(gender: number | string) {
  if (gender === 1 || gender === 'male') return '男'
  if (gender === 0 || gender === 'female') return '女'
  return '未知'
}

/** 加载音色列表 */
async function loadVoices() {
  loading.value = true
  try {
    const params: Record<string, any> = {
      page: currentPage.value,
      limit: pageSize.value,
    }
    if (searchForm.keyword) params.search = searchForm.keyword
    if (searchForm.is_available !== undefined) params.is_available = searchForm.is_available
    if (searchForm.voice_type) params.voice_type = searchForm.voice_type

    const res = await getVoices(params)
    const data = res?.data || res
    voices.value = data?.data || data?.items || data?.results || (Array.isArray(data) ? data : [])
    total.value = data?.total || (Array.isArray(data) ? data.length : 0)
  } catch (err) {
    console.error('加载音色列表失败:', err)
    if (!isHandledError(err)) ElMessage.error('加载音色列表失败')
  } finally {
    loading.value = false
  }
}

/** 加载统计信息 */
async function loadStats() {
  try {
    const res = await getVoiceStatistics()
    const data = res?.data || res || {}

    const genderStats = data.by_gender || []
    let maleCount = 0
    let femaleCount = 0
    genderStats.forEach((item: any) => {
      const count = item.count || 0
      if (item.gender === 1 || item.gender === 'male') maleCount += count
      else if (item.gender === 0 || item.gender === 'female') femaleCount += count
    })

    voiceStats.value = {
      total: data.total || 0,
      available: data.available || 0,
      male: maleCount,
      female: femaleCount,
    }
  } catch {
    // 使用默认值
  }
}

/** 重置搜索 */
function resetSearch() {
  searchForm.keyword = ''
  searchForm.is_available = undefined
  searchForm.voice_type = ''
  currentPage.value = 1
  loadVoices()
}

/** 切换音色状态 */
async function handleToggleStatus(voice: any) {
  try {
    // 后端 VoiceViewSet.lookup_field = 'voice_id'，传主键 id 会 404
    await toggleVoiceStatus(voice.voice_id)
    ElMessage.success('状态更新成功')
  } catch {
    voice.is_available = !voice.is_available
  }
}

/** 试听音色 */
async function handlePreview(voice: any) {
  if (!audioPlayer.value) return

  if (currentPlayingId.value === voice.id) {
    audioPlayer.value.pause()
    audioPlayer.value.currentTime = 0
    currentPlayingId.value = null
    return
  }

  try {
    currentPlayingId.value = voice.id
    const blob = await previewVoice(voice.voice_id)
    const url = URL.createObjectURL(blob as unknown as Blob)
    audioPlayer.value.src = url
    audioPlayer.value.play().catch(() => {
      ElMessage.warning('音频播放失败')
      currentPlayingId.value = null
    })
    audioPlayer.value.onended = () => {
      currentPlayingId.value = null
      URL.revokeObjectURL(url)
    }
  } catch (err) {
    console.error('音色试听失败:', err)
    if (!isHandledError(err)) ElMessage.warning('音频获取失败，请确认音色文件存在')
    currentPlayingId.value = null
  }
}

/** 新增音色 */
function handleAdd() {
  isEdit.value = false
  editId.value = null
  form.voice_id = ''
  form.name = ''
  form.description = ''
  form.voice_type = 'system'
  form.gender = 2
  form.tagsStr = ''
  form.is_available = true
  showDialog.value = true
}

/** 编辑音色 */
function handleEdit(voice: any) {
  isEdit.value = true
  // 后端 lookup_field = 'voice_id'
  editId.value = voice.voice_id
  form.voice_id = voice.voice_id || ''
  form.name = voice.name || ''
  form.description = voice.description || ''
  form.voice_type = voice.voice_type || 'system'
  form.gender = voice.gender ?? 2
  form.tagsStr = (voice.tags || []).join(', ')
  form.is_available = voice.is_available ?? true
  showDialog.value = true
}

/** 提交表单 */
async function handleSubmit() {
  if (!formRef.value) return
  await formRef.value.validate(async (valid) => {
    if (!valid) return
    submitting.value = true
    try {
      const payload: Record<string, any> = {
        voice_id: form.voice_id,
        name: form.name,
        description: form.description,
        voice_type: form.voice_type,
        gender: form.gender,
        is_available: form.is_available,
        tags: form.tagsStr ? form.tagsStr.split(/[,，]/).map((s: string) => s.trim()).filter(Boolean) : [],
      }

      if (isEdit.value && editId.value) {
        await updateVoice(editId.value, payload)
        ElMessage.success('更新成功')
      } else {
        await createVoice(payload)
        ElMessage.success('创建成功')
      }
      showDialog.value = false
      loadVoices()
      loadStats()
    } catch {
      // 错误已在拦截器中处理
    } finally {
      submitting.value = false
    }
  })
}

/** 删除音色 */
async function handleDelete(voice: any) {
  try {
    await deleteVoice(voice.voice_id)
    ElMessage.success('删除成功')
    loadVoices()
    loadStats()
  } catch {
    // 错误已在拦截器中处理
  }
}

onMounted(() => {
  loadVoices()
  loadStats()
})
</script>
