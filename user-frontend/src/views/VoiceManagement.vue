<template>
  <div class="voice-management-page">
    <Header />

    <div class="voice-management-content">
      <el-page-header @back="$router.back()">
        <template #content>
          <span class="page-title">音色管理</span>
        </template>
        <template #extra>
          <el-button type="primary" @click="showCreateDialog = true">
            <el-icon><Plus /></el-icon>
            创建音色
          </el-button>
        </template>
      </el-page-header>

      <!-- 统计信息 -->
      <div class="stats-bar">
        <el-tag type="info">共 {{ voiceList.length }} 个音色</el-tag>
        <el-tag v-if="genderFilter" closable @close="genderFilter = ''">
          性别: {{ genderFilter === 'male' ? '男' : '女' }}
        </el-tag>
        <el-tag v-if="languageFilter" closable @close="languageFilter = ''">
          语言: {{ languageFilter }}
        </el-tag>
        <el-tag v-if="styleFilter" closable @close="styleFilter = ''">
          风格: {{ styleFilter }}
        </el-tag>
      </div>

      <!-- 筛选栏 -->
      <el-card shadow="hover" class="filter-card">
        <div class="filter-bar">
          <el-input
            v-model="searchText"
            placeholder="搜索音色名称或描述..."
            clearable
            :prefix-icon="Search"
            class="filter-search"
          />
          <el-select v-model="genderFilter" placeholder="性别" clearable class="filter-select">
            <el-option label="男" value="male" />
            <el-option label="女" value="female" />
          </el-select>
          <el-select v-model="languageFilter" placeholder="语言" clearable class="filter-select">
            <el-option
              v-for="lang in availableLanguages"
              :key="lang"
              :label="lang"
              :value="lang"
            />
          </el-select>
          <el-select v-model="styleFilter" placeholder="风格" clearable class="filter-select">
            <el-option
              v-for="style in availableStyles"
              :key="style"
              :label="style"
              :value="style"
            />
          </el-select>
        </div>
      </el-card>

      <!-- 音色网格 -->
      <div v-loading="loading" class="voice-grid">
        <el-empty
          v-if="!loading && loadError"
          class="voice-empty"
          description="音色列表加载失败，请重试"
          :image-size="80"
        >
          <el-button type="primary" :loading="loading" @click="loadVoices">重试</el-button>
        </el-empty>
        <el-empty
          v-else-if="!loading && filteredVoices.length === 0"
          class="voice-empty"
          :description="voiceList.length === 0 ? '暂无音色数据' : '没有找到匹配的音色'"
          :image-size="80"
        >
          <el-button v-if="voiceList.length > 0" @click="resetFilters">清空筛选条件</el-button>
        </el-empty>

        <div
          v-for="voice in paginatedVoices"
          :key="voice.id"
          class="voice-card"
          :class="{
            'is-playing': currentPlayingId === voice.id,
            'is-selected': selectedVoiceId === voice.id
          }"
          @click="handlePreview(voice)"
        >
          <!-- 播放状态指示 -->
          <div v-if="currentPlayingId === voice.id" class="playing-indicator">
            <span /><span /><span /><span />
          </div>

          <!-- 音色图标 -->
          <div class="voice-avatar" :class="voice.gender === 'male' ? 'avatar-male' : 'avatar-female'">
            <el-icon :size="32">
              <Male v-if="voice.gender === 'male'" />
              <Female v-else />
            </el-icon>
          </div>

          <!-- 音色信息 -->
          <div class="voice-info">
            <h4 class="voice-name" :title="voice.name">{{ voice.name }}</h4>
            <p v-if="voice.description" class="voice-desc" :title="voice.description">
              {{ voice.description }}
            </p>
            <div class="voice-tags">
              <el-tag size="small" :type="voice.gender === 'male' ? '' : 'danger'">
                {{ voice.gender === 'male' ? '男' : voice.gender === 'female' ? '女' : '未知' }}
              </el-tag>
              <el-tag v-if="voice.age !== 'unknown'" size="small" type="info">{{ voice.age }}</el-tag>
              <el-tag v-if="voice.language" size="small" type="success">{{ voice.language }}</el-tag>
              <el-tag v-if="voice.style" size="small" type="warning">{{ voice.style }}</el-tag>
            </div>
          </div>

          <!-- 操作按钮 -->
          <div class="voice-actions">
            <el-button
              size="small"
              :type="compareList.some(v => v.id === voice.id) ? 'warning' : 'default'"
              @click.stop="toggleCompare(voice)"
            >
              {{ compareList.some(v => v.id === voice.id) ? '取消对比' : '对比' }}
            </el-button>
            <el-button
              size="small"
              type="primary"
              plain
              @click.stop="selectedVoiceId = voice.id"
            >
              详情
            </el-button>
          </div>
        </div>
      </div>

      <!-- 分页 -->
      <div v-if="filteredVoices.length > pageSize" class="pagination-wrapper">
        <el-pagination
          v-model:current-page="currentPage"
          :page-size="pageSize"
          :total="filteredVoices.length"
          layout="prev, pager, next, total"
          background
        />
      </div>

      <!-- 音色对比面板 -->
      <el-drawer
        v-model="showCompareDrawer"
        title="音色对比"
        direction="btt"
        size="auto"
        :z-index="2000"
      >
        <div v-if="compareList.length === 0" class="compare-empty">
          <el-empty description="请先选择要对比的音色" :image-size="60" />
        </div>
        <div v-else class="compare-panel">
          <div class="compare-grid">
            <div v-for="voice in compareList" :key="voice.id" class="compare-item">
              <div class="compare-header">
                <span class="compare-name">{{ voice.name }}</span>
                <el-button
                  text
                  type="danger"
                  size="small"
                  @click="removeCompare(voice.id)"
                >
                  移除
                </el-button>
              </div>
              <div class="compare-tags">
                <el-tag size="small">{{ voice.gender === 'male' ? '男' : '女' }}</el-tag>
                <el-tag v-if="voice.language" size="small" type="success">{{ voice.language }}</el-tag>
                <el-tag v-if="voice.style" size="small" type="warning">{{ voice.style }}</el-tag>
              </div>
              <div class="compare-audio-row">
                <el-button
                  size="small"
                  :loading="compareLoadingId === voice.id"
                  :disabled="comparePlayingId !== null && comparePlayingId !== voice.id"
                  @click="playCompareVoice(voice)"
                >
                  <el-icon><VideoPlay /></el-icon>
                  {{ comparePlayingId === voice.id ? '播放中' : '试听' }}
                </el-button>
                <span class="compare-audio-hint">音频由服务端合成后播放</span>
              </div>
            </div>
          </div>
          <div class="compare-actions">
            <el-button @click="clearCompare">清空对比</el-button>
            <span class="compare-hint">最多同时对比 4 个音色</span>
          </div>
        </div>
      </el-drawer>

      <!-- 音色详情面板 -->
      <el-drawer
        v-model="showDetailDrawer"
        title="音色详情"
        direction="rtl"
        size="400px"
      >
        <div v-if="selectedVoice" class="detail-panel">
          <div class="detail-avatar" :class="selectedVoice.gender === 'male' ? 'avatar-male' : 'avatar-female'">
            <el-icon :size="48">
              <Male v-if="selectedVoice.gender === 'male'" />
              <Female v-else />
            </el-icon>
          </div>
          <h3>{{ selectedVoice.name }}</h3>
          <p v-if="selectedVoice.description" class="detail-desc">{{ selectedVoice.description }}</p>

          <el-descriptions :column="1" border size="small" class="detail-info">
            <el-descriptions-item label="ID">{{ selectedVoice.id }}</el-descriptions-item>
            <el-descriptions-item label="性别">
              {{ selectedVoice.gender === 'male' ? '男' : selectedVoice.gender === 'female' ? '女' : '未知' }}
            </el-descriptions-item>
            <el-descriptions-item label="年龄段">{{ selectedVoice.age || '未知' }}</el-descriptions-item>
            <el-descriptions-item label="语言">{{ selectedVoice.language || '未知' }}</el-descriptions-item>
            <el-descriptions-item label="风格">{{ selectedVoice.style || '未知' }}</el-descriptions-item>
          </el-descriptions>

          <div class="detail-tags">
            <span class="detail-tags-label">标签:</span>
            <el-tag
              v-for="tag in selectedVoice.tags"
              :key="tag"
              size="small"
              class="detail-tag-item"
            >{{ tag }}</el-tag>
          </div>

          <div class="detail-preview">
            <h4>试听预览</h4>
            <div class="detail-preview-controls">
              <el-input
                v-model="previewText"
                type="textarea"
                :rows="2"
                placeholder="输入文本进行语音预览（留空则播放参考音频）"
              />
              <el-button
                type="primary"
                :loading="previewLoading"
                :disabled="currentPlayingId === selectedVoice.id && previewLoading"
                @click="handleCustomPreview(selectedVoice)"
              >
                <el-icon><VideoPlay /></el-icon>
                {{ previewText.trim() ? '合成预览' : '播放参考音频' }}
              </el-button>
            </div>
          </div>
        </div>
      </el-drawer>
    </div>

    <!-- 创建音色弹窗 -->
    <el-dialog v-model="showCreateDialog" title="创建音色" width="520px" @closed="resetCreateForm">
      <el-form :model="createForm" label-width="80px">
        <el-form-item label="名称" required>
          <el-input v-model="createForm.name" placeholder="请输入音色名称" maxlength="30" show-word-limit />
        </el-form-item>
        <el-form-item label="描述">
          <el-input
            v-model="createForm.description"
            type="textarea"
            :rows="3"
            placeholder="描述音色的声音特点，如：温暖沉稳的中年男声，适合朗读有声书..."
            maxlength="200"
            show-word-limit
          />
        </el-form-item>
        <el-form-item label="性别" required>
          <el-radio-group v-model="createForm.gender">
            <el-radio-button value="male">男</el-radio-button>
            <el-radio-button value="female">女</el-radio-button>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="语言">
          <el-select v-model="createForm.language" placeholder="选择语言" clearable>
            <el-option
              v-for="lang in availableLanguages"
              :key="lang"
              :label="lang"
              :value="lang"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="风格">
          <el-select v-model="createForm.style" placeholder="选择风格" clearable>
            <el-option
              v-for="style in availableStyles"
              :key="style"
              :label="style"
              :value="style"
            />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showCreateDialog = false">取消</el-button>
        <el-button type="primary" :loading="creating" @click="handleCreateVoice">
          创建
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch, onMounted, onUnmounted } from 'vue'
import { ElMessage } from 'element-plus'
import { Search, Plus, Male, Female, VideoPlay } from '@element-plus/icons-vue'
import Header from '@/components/Header.vue'
import { getVoices, previewVoiceWithText } from '@/api/novel'
import { isHandledError } from '@/api/request'

/** 音色数据接口 */
interface Voice {
  id: string
  name: string
  description: string
  tags: string[]
  gender: 'male' | 'female' | 'unknown'
  age: string
  language: string
  style: string
}

/** 创建音色表单 */
interface CreateForm {
  name: string
  description: string
  gender: 'male' | 'female'
  language: string
  style: string
}

// ========== 状态 ==========
const loading = ref(false)
const loadError = ref(false)
const voiceList = ref<Voice[]>([])
const searchText = ref('')
const genderFilter = ref('')
const languageFilter = ref('')
const styleFilter = ref('')
const currentPage = ref(1)
const pageSize = 24

// 预览相关
const currentPlayingId = ref<string | null>(null)
const audioElement = ref<HTMLAudioElement | null>(null)
const previewText = ref('')
const previewLoading = ref(false)

// 对比相关
const compareList = ref<Voice[]>([])
const showCompareDrawer = ref(false)
const comparePlayingId = ref<string | null>(null)
const compareLoadingId = ref<string | null>(null)
const compareAudioElement = ref<HTMLAudioElement | null>(null)

// 详情相关
const selectedVoiceId = ref<string | null>(null)
const showDetailDrawer = ref(false)

// 创建相关
const showCreateDialog = ref(false)
const creating = ref(false)
const createForm = ref<CreateForm>({
  name: '',
  description: '',
  gender: 'female',
  language: '',
  style: '',
})

// ========== 计算属性 ==========

/** 可选语言列表 */
const availableLanguages = computed(() => {
  const langSet = new Set<string>()
  voiceList.value.forEach(v => {
    if (v.language) langSet.add(v.language)
  })
  return [...langSet].sort()
})

/** 可选风格列表 */
const availableStyles = computed(() => {
  const styleSet = new Set<string>()
  voiceList.value.forEach(v => {
    if (v.style) styleSet.add(v.style)
  })
  return [...styleSet].sort()
})

/** 筛选后的音色列表 */
const filteredVoices = computed(() => {
  let result = [...voiceList.value]

  // 关键词搜索
  if (searchText.value.trim()) {
    const keyword = searchText.value.trim().toLowerCase()
    result = result.filter(v =>
      v.name.toLowerCase().includes(keyword) ||
      v.description.toLowerCase().includes(keyword) ||
      v.tags.some(tag => tag.toLowerCase().includes(keyword))
    )
  }

  // 性别筛选
  if (genderFilter.value) {
    result = result.filter(v => v.gender === genderFilter.value)
  }

  // 语言筛选
  if (languageFilter.value) {
    result = result.filter(v => v.language === languageFilter.value)
  }

  // 风格筛选
  if (styleFilter.value) {
    result = result.filter(v => v.style === styleFilter.value)
  }

  return result
})

/** 当前页的音色列表 */
const paginatedVoices = computed(() => {
  const start = (currentPage.value - 1) * pageSize
  return filteredVoices.value.slice(start, start + pageSize)
})

/** 当前选中的音色详情 */
const selectedVoice = computed(() => {
  if (!selectedVoiceId.value) return null
  return voiceList.value.find(v => v.id === selectedVoiceId.value) || null
})

// ========== 方法 ==========

/**
 * 解析单个音色对象（字段缺失时补默认值，避免使用 any 断言）
 */
function normalizeVoice(value: unknown): Voice | null {
  if (!value || typeof value !== 'object') return null
  const raw = value as Record<string, unknown>
  if (typeof raw.id !== 'string' || typeof raw.name !== 'string') return null

  return {
    id: raw.id,
    name: raw.name,
    description: typeof raw.description === 'string' ? raw.description : '',
    tags: Array.isArray(raw.tags)
      ? raw.tags.filter((tag): tag is string => typeof tag === 'string')
      : [],
    gender: raw.gender === 'male' ? 'male' : raw.gender === 'female' ? 'female' : 'unknown',
    age: typeof raw.age === 'string' ? raw.age : 'unknown',
    language: typeof raw.language === 'string' ? raw.language : '',
    style: typeof raw.style === 'string' ? raw.style : '',
  }
}

/**
 * 解析音色列表响应
 * 兼容裸数组、{ data: [...] } 与 { voices: [...] } 三种形态
 */
function parseVoiceList(res: unknown): Voice[] {
  const payload =
    res && typeof res === 'object' && !Array.isArray(res) && 'data' in res
      ? (res as { data: unknown }).data
      : res

  const list = Array.isArray(payload)
    ? payload
    : payload &&
        typeof payload === 'object' &&
        Array.isArray((payload as { voices?: unknown }).voices)
      ? (payload as { voices: unknown[] }).voices
      : []

  return list.map(normalizeVoice).filter((voice): voice is Voice => voice !== null)
}

/** 加载音色列表 */
async function loadVoices() {
  loading.value = true
  loadError.value = false
  try {
    const res = await getVoices()
    voiceList.value = parseVoiceList(res)
  } catch (error) {
    loadError.value = true
    // 拦截器已提示过的错误不再重复弹窗
    if (!isHandledError(error)) {
      ElMessage.error('音色列表加载失败，请重试')
    }
  } finally {
    loading.value = false
  }
}

/** 重置筛选条件 */
function resetFilters() {
  searchText.value = ''
  genderFilter.value = ''
  languageFilter.value = ''
  styleFilter.value = ''
}

/** 播放/暂停音色预览（通过 axios 带认证获取音频 blob） */
async function handlePreview(voice: Voice) {
  // 如果正在播放同一个音色，停止播放
  if (currentPlayingId.value === voice.id) {
    stopPlaying()
    return
  }

  // 停止之前的播放
  stopPlaying()
  currentPlayingId.value = voice.id

  try {
    const blob = await previewVoiceWithText(voice.id, '')
    if (!(blob instanceof Blob)) {
      throw new Error('音频响应格式错误')
    }
    const url = URL.createObjectURL(blob)
    const audio = new Audio(url)
    audioElement.value = audio

    audio.play().catch(() => {
      ElMessage.warning('音频播放失败')
      currentPlayingId.value = null
    })

    audio.addEventListener('ended', () => {
      currentPlayingId.value = null
      audioElement.value = null
      URL.revokeObjectURL(url)
    })

    audio.addEventListener('error', () => {
      ElMessage.warning('音频加载失败，请确认音色文件存在')
      currentPlayingId.value = null
      audioElement.value = null
      URL.revokeObjectURL(url)
    })
  } catch (error) {
    // 拦截器已提示过的错误不再重复弹窗
    if (!isHandledError(error)) {
      ElMessage.warning('音频获取失败')
    }
    currentPlayingId.value = null
  }
}

/** 自定义文本预览 */
async function handleCustomPreview(voice: Voice) {
  if (!previewText.value.trim()) {
    handlePreview(voice)
    return
  }

  previewLoading.value = true
  stopPlaying()
  currentPlayingId.value = voice.id

  try {
    const blob = await previewVoiceWithText(voice.id, previewText.value.trim())
    if (!(blob instanceof Blob)) {
      throw new Error('音频响应格式错误')
    }
    const url = URL.createObjectURL(blob)

    const audio = new Audio(url)
    audioElement.value = audio

    audio.play().catch(() => {
      ElMessage.warning('音频合成失败，请稍后重试')
      currentPlayingId.value = null
    })

    audio.addEventListener('ended', () => {
      currentPlayingId.value = null
      audioElement.value = null
      URL.revokeObjectURL(url)
    })

    audio.addEventListener('error', () => {
      ElMessage.warning('音频播放失败')
      currentPlayingId.value = null
      audioElement.value = null
      URL.revokeObjectURL(url)
    })
  } catch {
    // 错误已在拦截器中处理
    currentPlayingId.value = null
  } finally {
    previewLoading.value = false
  }
}

/** 停止当前播放 */
function stopPlaying() {
  if (audioElement.value) {
    audioElement.value.pause()
    audioElement.value.src = ''
    audioElement.value = null
  }
  currentPlayingId.value = null
}

/** 对比抽屉内试听（后端预览接口为 POST，需带鉴权，故走服务端合成返回的音频） */
async function playCompareVoice(voice: Voice) {
  if (comparePlayingId.value === voice.id) {
    stopComparePlaying()
    return
  }

  stopPlaying()
  stopComparePlaying()
  compareLoadingId.value = voice.id

  try {
    const blob = await previewVoiceWithText(voice.id, '')
    if (!(blob instanceof Blob)) {
      throw new Error('音频响应格式错误')
    }

    const url = URL.createObjectURL(blob)
    const audio = new Audio(url)
    compareAudioElement.value = audio
    comparePlayingId.value = voice.id

    audio.addEventListener('ended', () => {
      comparePlayingId.value = null
      compareAudioElement.value = null
      URL.revokeObjectURL(url)
    })
    audio.addEventListener('error', () => {
      ElMessage.warning('音频播放失败，请确认音色文件存在')
      comparePlayingId.value = null
      compareAudioElement.value = null
      URL.revokeObjectURL(url)
    })

    await audio.play()
  } catch (error) {
    // 拦截器已提示过的错误不再重复弹窗
    if (!isHandledError(error)) {
      ElMessage.warning('音频获取失败')
    }
    comparePlayingId.value = null
    compareAudioElement.value = null
  } finally {
    compareLoadingId.value = null
  }
}

/** 停止对比试听 */
function stopComparePlaying() {
  if (compareAudioElement.value) {
    compareAudioElement.value.pause()
    compareAudioElement.value.src = ''
    compareAudioElement.value = null
  }
  comparePlayingId.value = null
}

/** 切换对比状态 */
function toggleCompare(voice: Voice) {
  const index = compareList.value.findIndex(v => v.id === voice.id)
  if (index >= 0) {
    compareList.value.splice(index, 1)
    if (compareList.value.length === 0) {
      showCompareDrawer.value = false
    }
  } else {
    if (compareList.value.length >= 4) {
      ElMessage.warning('最多同时对比 4 个音色')
      return
    }
    compareList.value.push(voice)
    showCompareDrawer.value = true
  }
}

/** 移除对比音色 */
function removeCompare(voiceId: string) {
  const index = compareList.value.findIndex(v => v.id === voiceId)
  if (index >= 0) {
    compareList.value.splice(index, 1)
  }
  if (compareList.value.length === 0) {
    showCompareDrawer.value = false
  }
}

/** 清空对比 */
function clearCompare() {
  compareList.value = []
  showCompareDrawer.value = false
}

/** 创建音色 */
async function handleCreateVoice() {
  if (!createForm.value.name.trim()) {
    ElMessage.warning('请输入音色名称')
    return
  }

  creating.value = true
  try {
    // 调用后端音色创建接口（如果有的话）
    // 目前后端暂无创建接口，这里先展示提交逻辑
    ElMessage.info('音色创建功能即将开放，敬请期待')
    showCreateDialog.value = false
    resetCreateForm()
  } catch {
    // 错误已在拦截器中处理
  } finally {
    creating.value = false
  }
}

/** 重置创建表单 */
function resetCreateForm() {
  createForm.value = {
    name: '',
    description: '',
    gender: 'female',
    language: '',
    style: '',
  }
}

// 监听选中音色变化，打开详情抽屉
watch(selectedVoiceId, (newVal) => {
  if (newVal) {
    showDetailDrawer.value = true
  }
})

watch(showDetailDrawer, (visible) => {
  if (!visible) {
    selectedVoiceId.value = null
  }
})

// 筛选条件变化时重置页码
watch([searchText, genderFilter, languageFilter, styleFilter], () => {
  currentPage.value = 1
})

// ========== 生命周期 ==========
onMounted(() => {
  loadVoices()
})

onUnmounted(() => {
  stopPlaying()
  stopComparePlaying()
})
</script>

<style lang="scss" scoped>
.voice-management-page {
  min-height: 100vh;
  background: var(--bg-color, #f5f7fa);
  transition: background-color 0.3s;
}

.voice-management-content {
  max-width: 1400px;
  margin: 0 auto;
  padding: 24px;
}

.page-title {
  font-size: 18px;
  font-weight: 600;
}

.stats-bar {
  margin-top: 16px;
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.filter-card {
  margin-top: 16px;

  :deep(.el-card__body) {
    padding: 16px;
  }
}

.filter-bar {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
}

.filter-search {
  flex: 1;
  min-width: 200px;
}

.filter-select {
  width: 140px;
}

// 音色网格
.voice-grid {
  margin-top: 20px;
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
  gap: 16px;
  min-height: 200px;
}

.voice-empty {
  grid-column: 1 / -1;
}

.voice-card {
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: 12px;
  padding: 20px;
  cursor: pointer;
  transition: all 0.3s ease;
  border: 2px solid transparent;
  position: relative;
  overflow: hidden;

  &:hover {
    transform: translateY(-2px);
    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.08);
  }

  &.is-playing {
    border-color: var(--el-color-primary);
    box-shadow: 0 0 0 1px var(--el-color-primary-light-7);
  }

  &.is-selected {
    border-color: var(--el-color-success);
  }
}

// 播放动效
.playing-indicator {
  position: absolute;
  top: 12px;
  right: 12px;
  display: flex;
  align-items: flex-end;
  gap: 2px;
  height: 16px;

  span {
    width: 3px;
    background: var(--el-color-primary);
    border-radius: 1px;
    animation: playing-bar 0.6s ease-in-out infinite;

    &:nth-child(1) { height: 8px; animation-delay: 0s; }
    &:nth-child(2) { height: 14px; animation-delay: 0.15s; }
    &:nth-child(3) { height: 10px; animation-delay: 0.3s; }
    &:nth-child(4) { height: 12px; animation-delay: 0.45s; }
  }
}

@keyframes playing-bar {
  0%, 100% { transform: scaleY(0.4); }
  50% { transform: scaleY(1); }
}

.voice-avatar {
  width: 56px;
  height: 56px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 12px;
  transition: background-color 0.3s;

  &.avatar-male {
    background: var(--el-color-primary-light-9);
    color: var(--el-color-primary);

    :deep(.el-icon) {
      color: var(--el-color-primary);
    }
  }

  &.avatar-female {
    background: var(--el-color-danger-light-9);
    color: var(--el-color-danger);

    :deep(.el-icon) {
      color: var(--el-color-danger);
    }
  }
}

.voice-info {
  flex: 1;
  min-width: 0;
}

.voice-name {
  margin: 0 0 4px;
  font-size: 15px;
  font-weight: 600;
  color: var(--text-primary, #333);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.voice-desc {
  margin: 0 0 8px;
  font-size: 12px;
  color: var(--text-secondary, #999);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  line-height: 1.4;
}

.voice-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}

.voice-actions {
  margin-top: 12px;
  display: flex;
  gap: 8px;
}

// 分页
.pagination-wrapper {
  margin-top: 24px;
  display: flex;
  justify-content: center;
}

// 对比面板
.compare-empty {
  padding: 40px 0;
}

.compare-panel {
  padding: 8px 0;
}

.compare-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  gap: 16px;
}

.compare-item {
  background: var(--bg-card);
  border-radius: 12px;
  padding: 16px;
  border: 1px solid var(--border-color);
}

.compare-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
}

.compare-name {
  font-weight: 600;
  color: var(--text-primary, #333);
}

.compare-tags {
  display: flex;
  gap: 4px;
  margin-bottom: 12px;
}

.compare-audio-row {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.compare-audio-hint {
  color: var(--text-secondary, #999);
  font-size: 12px;
}

.compare-actions {
  margin-top: 16px;
  display: flex;
  align-items: center;
  gap: 12px;
}

.compare-hint {
  color: var(--text-secondary, #999);
  font-size: 13px;
}

// 详情面板
.detail-panel {
  text-align: center;

  h3 {
    margin: 12px 0 4px;
    font-size: 20px;
    color: var(--text-primary, #333);
  }

  .detail-desc {
    color: var(--text-secondary, #999);
    font-size: 14px;
    margin: 0 0 16px;
  }
}

.detail-avatar {
  width: 80px;
  height: 80px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  margin: 0 auto;

  &.avatar-male {
    background: var(--el-color-primary-light-9);

    :deep(.el-icon) {
      color: var(--el-color-primary);
    }
  }

  &.avatar-female {
    background: var(--el-color-danger-light-9);

    :deep(.el-icon) {
      color: var(--el-color-danger);
    }
  }
}

.detail-info {
  margin: 16px 0;
  text-align: left;
}

.detail-tags {
  margin: 16px 0;
  text-align: left;

  .detail-tags-label {
    display: block;
    font-size: 13px;
    color: var(--text-secondary, #999);
    margin-bottom: 8px;
  }

  .detail-tag-item {
    margin: 0 4px 4px 0;
  }
}

.detail-preview {
  margin-top: 24px;
  text-align: left;
  border-top: 1px solid var(--border-color);
  padding-top: 16px;

  h4 {
    margin: 0 0 12px;
    font-size: 15px;
    color: var(--text-primary, #333);
  }
}

.detail-preview-controls {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

// 暗色主题适配
html.dark {
  .voice-card {
    background: var(--el-bg-color-overlay);
    border-color: var(--el-border-color-darker);

    &:hover {
      box-shadow: 0 8px 24px rgba(0, 0, 0, 0.25);
    }
  }

  .voice-avatar.avatar-female {
    background: rgba(245, 108, 108, 0.15);
  }

  .compare-item {
    background: var(--el-bg-color-overlay);
    border-color: var(--el-border-color-darker);
  }
}
</style>
