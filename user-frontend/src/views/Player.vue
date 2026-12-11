<template>
  <div class="player-page">
    <Header />

    <div class="player-content">
      <!-- 顶部导航栏 -->
      <div class="top-nav">
        <el-page-header @back="$router.back()">
          <template #content>
            <span class="page-title">{{ novel?.title || '加载中...' }}</span>
          </template>
        </el-page-header>

        <!-- 章节导航 -->
        <div class="chapter-nav">
          <el-button :disabled="currentChapter <= 1" @click="switchChapter(currentChapter - 1)">
            <el-icon><ArrowLeft /></el-icon>
            上一章
          </el-button>

          <el-select
            v-model="currentChapter"
            placeholder="选择章节"
            style="width: 200px"
            @change="switchChapter"
          >
            <el-option
              v-for="ch in chapters"
              :key="ch.id"
              :label="`第${ch.id}章 ${ch.title}`"
              :value="ch.id"
            />
          </el-select>

          <el-button :disabled="currentChapter >= chapters.length" @click="switchChapter(currentChapter + 1)">
            下一章
            <el-icon><ArrowRight /></el-icon>
          </el-button>
        </div>

        <!-- 功能按钮 -->
        <div class="nav-actions">
          <el-tooltip content="阅读模式">
            <el-button :type="showReadingMode ? 'primary' : 'default'" circle @click="showReadingMode = !showReadingMode">
              <el-icon><Reading /></el-icon>
            </el-button>
          </el-tooltip>

          <el-dropdown trigger="click" @command="handleDownload">
            <el-button circle :loading="downloading">
              <el-icon><Download /></el-icon>
            </el-button>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="wav">
                  <el-icon><Headset /></el-icon>
                  下载本章 WAV
                </el-dropdown-item>
                <el-dropdown-item command="mp3">
                  <el-icon><Headset /></el-icon>
                  下载本章 MP3
                </el-dropdown-item>
                <el-dropdown-item divided command="full">
                  <el-icon><FolderOpened /></el-icon>
                  下载全本音频
                </el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </div>

      <!-- 主体布局 -->
      <el-row :gutter="24" style="margin-top: 16px">
        <!-- 左侧：阅读模式 -->
        <el-col v-if="showReadingMode" :span="10">
          <el-card shadow="hover" class="reading-card">
            <template #header>
              <div class="card-header">
                <span>第{{ currentChapter }}章 {{ currentChapterTitle }}</span>
                <el-tag v-if="synthesisSegments.length > 0" type="info" size="small">
                  {{ synthesisSegments.length }} 段
                </el-tag>
              </div>
            </template>

            <div v-if="synthesisLoading" class="reading-loading">
              <el-icon class="is-loading" :size="24"><Loading /></el-icon>
              <span>加载文本中...</span>
            </div>

            <div v-else-if="synthesisSegments.length === 0" class="reading-empty">
              <el-empty description="暂无结构化文本" :image-size="64" />
            </div>

            <div v-else ref="readingPanelRef" class="reading-body">
              <div
                v-for="(seg, index) in synthesisSegments"
                :key="index"
                :ref="(el) => setSegmentRef(el as HTMLElement, index)"
                :class="[
                  'reading-segment',
                  `speaker-${seg.type || 'unknown'}`,
                  { active: index === currentSegmentIndex },
                ]"
                @click="jumpToSegment(index)"
              >
                <span v-if="seg.speaker && seg.speaker !== '旁白'" class="segment-speaker">
                  {{ seg.speaker }}：
                </span>
                <span class="segment-text">{{ seg.text }}</span>
              </div>
            </div>
          </el-card>
        </el-col>

        <!-- 右侧：播放器 + 段落列表 -->
        <el-col :span="showReadingMode ? 14 : 24">
          <!-- 播放器卡片 -->
          <el-card shadow="hover">
            <!-- 波形显示 -->
            <div class="waveform-container">
              <div ref="waveformRef" class="waveform" />
              <div v-if="loading" class="waveform-loading">
                <el-icon class="is-loading" :size="32"><Loading /></el-icon>
                <span>加载音频中...</span>
              </div>
              <div v-else-if="audioError" class="waveform-loading">
                <el-icon :size="32"><WarningFilled /></el-icon>
                <span>音频加载失败，可能是该章节尚未合成</span>
                <el-button type="primary" size="small" :loading="loading" @click="loadAudio">
                  重试
                </el-button>
              </div>
            </div>

            <!-- 播放控制 -->
            <div class="player-controls">
              <div class="control-buttons">
                <el-button circle @click="skipBackward" title="后退 10 秒">
                  <el-icon><DArrowLeft /></el-icon>
                </el-button>
                <el-button type="primary" circle size="large" @click="togglePlay">
                  <el-icon :size="24">
                    <component :is="playing ? 'VideoPause' : 'VideoPlay'" />
                  </el-icon>
                </el-button>
                <el-button circle @click="skipForward" title="前进 10 秒">
                  <el-icon><DArrowRight /></el-icon>
                </el-button>
              </div>

              <div class="control-info">
                <span class="time">{{ formatTime(currentTime) }}</span>
                <el-slider
                  v-model="seekValue"
                  :max="duration"
                  :step="0.1"
                  :show-tooltip="false"
                  @input="handleSeek"
                  style="flex: 1; margin: 0 16px"
                />
                <span class="time">{{ formatTime(duration) }}</span>
              </div>

              <div class="control-extra">
                <div class="volume-control">
                  <el-icon @click="toggleMute" style="cursor: pointer">
                    <component :is="muted ? 'Mute' : 'Headset'" />
                  </el-icon>
                  <el-slider
                    v-model="volume"
                    :max="100"
                    :show-tooltip="false"
                    @input="handleVolumeChange"
                    style="width: 100px"
                  />
                </div>

                <el-select v-model="playbackRate" size="small" style="width: 80px" @change="handleRateChange">
                  <el-option label="0.5x" :value="0.5" />
                  <el-option label="0.75x" :value="0.75" />
                  <el-option label="1.0x" :value="1" />
                  <el-option label="1.25x" :value="1.25" />
                  <el-option label="1.5x" :value="1.5" />
                  <el-option label="2.0x" :value="2" />
                </el-select>
              </div>
            </div>
          </el-card>

          <!-- 段落列表卡片 -->
          <el-card shadow="hover" class="segment-card">
            <template #header>
              <div class="card-header">
                <span>段落列表</span>
                <el-tag v-if="segmentStatuses.length > 0" type="info" size="small">
                  {{ segmentStatuses.filter(s => s.has_audio).length }}/{{ segmentStatuses.length }} 已合成
                </el-tag>
              </div>
            </template>

            <div v-if="segmentsLoading" class="segment-loading">
              <el-icon class="is-loading" :size="20"><Loading /></el-icon>
              <span>加载段落状态...</span>
            </div>

            <div v-else-if="segmentStatuses.length === 0" class="segment-empty">
              <el-empty description="暂无段落数据" :image-size="48" />
            </div>

            <div v-else class="segment-list">
              <div
                v-for="(seg, index) in segmentStatuses"
                :key="index"
                :class="[
                  'segment-item',
                  {
                    active: index === currentSegmentIndex,
                    completed: seg.has_audio,
                    pending: !seg.has_audio,
                  },
                ]"
                @click="jumpToSegment(index)"
              >
                <div class="segment-index">{{ index + 1 }}</div>
                <div class="segment-info">
                  <div class="segment-meta">
                    <el-tag
                      v-if="seg.speaker && seg.speaker !== '旁白'"
                      size="small"
                      :type="seg.type === 'narrator' ? 'info' : 'primary'"
                    >
                      {{ seg.speaker }}
                    </el-tag>
                    <span class="segment-preview">{{ seg.text_preview }}</span>
                    <span v-if="seg.duration_sec" class="segment-duration">
                      {{ seg.duration_sec.toFixed(1) }}s
                    </span>
                  </div>
                </div>
                <div class="segment-status">
                  <el-icon v-if="seg.has_audio" color="var(--el-color-success)"><CircleCheckFilled /></el-icon>
                  <el-icon v-else color="var(--el-color-info)"><Clock /></el-icon>
                </div>
              </div>
            </div>
          </el-card>
        </el-col>
      </el-row>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted, nextTick, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useThemeStore } from '@/store'
import Header from '@/components/Header.vue'
import {
  getNovelDetail,
  getChapterList,
  getChapterAudio,
  getSynthesisJson,
  getSegments,
  getFullAudioUrl,
  getAudio,
} from '@/api/novel'
import WaveSurfer from 'wavesurfer.js'
import { isHandledError } from '@/api/request'

/** 小说信息 */
type NovelInfo = {
  id: string
  title: string
  author: string
  chapter_count: number
  status: string
}

/** 章节信息（后端仅返回 id / title） */
type ChapterInfo = {
  id: number
  title: string
}

/** 结构化文本段落（后端字段：type / text / speaker） */
type Segment = {
  text: string
  speaker?: string
  type?: string
  start_time?: number
  end_time?: number
}

/** 段落音频状态（后端字段：index / type / speaker / has_audio / duration_sec / text_preview） */
type SegmentStatus = {
  index: number
  type: string
  speaker: string
  has_audio: boolean
  duration_sec: number | null
  text_preview: string
}

const route = useRoute()
const router = useRouter()
const themeStore = useThemeStore()
const novelId = route.params.id as string
const currentChapter = ref(Number(route.params.chapter) || 1)

// 基础数据
const novel = ref<NovelInfo | null>(null)
const chapters = ref<ChapterInfo[]>([])
const waveformRef = ref<HTMLElement>()
const readingPanelRef = ref<HTMLElement>()

// 播放器状态
const loading = ref(false)
const audioError = ref(false)
const downloading = ref(false)
const playing = ref(false)
const currentTime = ref(0)
const duration = ref(0)
const seekValue = ref(0)
const volume = ref(80)
const muted = ref(false)
const playbackRate = ref(1)

// 阅读模式
const showReadingMode = ref(true)
const synthesisSegments = ref<Segment[]>([])
const synthesisLoading = ref(false)
const currentSegmentIndex = ref(-1)

// 段落状态
const segmentStatuses = ref<SegmentStatus[]>([])
const segmentsLoading = ref(false)

// 段落 DOM 引用
const segmentRefs = ref<(HTMLElement | null)[]>([])
let segmentDurationRatios: number[] = []

let wavesurfer: WaveSurfer | null = null

/** 当前章节标题 */
const currentChapterTitle = computed(() => {
  const chapter = chapters.value.find((ch) => ch.id === currentChapter.value)
  return chapter?.title || ''
})

/** 从响应中提取业务数据（兼容裸数据与 { data: ... } 包络） */
function payloadOf(res: unknown): unknown {
  if (res && typeof res === 'object' && !Array.isArray(res) && 'data' in res) {
    return (res as { data: unknown }).data
  }
  return res
}

/** 解析小说信息 */
function parseNovel(res: unknown): NovelInfo | null {
  const payload = payloadOf(res)
  if (!payload || typeof payload !== 'object') return null
  const raw = payload as Record<string, unknown>
  if (typeof raw.id !== 'string') return null
  return {
    id: raw.id,
    title: typeof raw.title === 'string' ? raw.title : '未命名小说',
    author: typeof raw.author === 'string' ? raw.author : '未知',
    chapter_count: typeof raw.chapter_count === 'number' ? raw.chapter_count : 0,
    status: typeof raw.status === 'string' ? raw.status : '',
  }
}

/** 解析章节列表 */
function parseChapters(res: unknown): ChapterInfo[] {
  const payload = payloadOf(res)
  const list = Array.isArray(payload) ? payload : []
  return list
    .map((item) => {
      const raw = (item ?? {}) as Record<string, unknown>
      const id = typeof raw.id === 'number' ? raw.id : Number(raw.id)
      return {
        id: Number.isFinite(id) ? id : 0,
        title: typeof raw.title === 'string' ? raw.title : '',
      }
    })
    .filter((chapter) => chapter.id > 0)
}

/** 解析结构化文本段落 */
function parseSegments(res: unknown): Segment[] {
  const payload = payloadOf(res)
  const list =
    payload && typeof payload === 'object' && Array.isArray((payload as { segments?: unknown }).segments)
      ? (payload as { segments: unknown[] }).segments
      : []

  return list.map((item) => {
    const raw = (item ?? {}) as Record<string, unknown>
    return {
      text: typeof raw.text === 'string' ? raw.text : '',
      speaker: typeof raw.speaker === 'string' ? raw.speaker : '',
      type: typeof raw.type === 'string' ? raw.type : '',
      start_time: typeof raw.start_time === 'number' ? raw.start_time : undefined,
      end_time: typeof raw.end_time === 'number' ? raw.end_time : undefined,
    }
  })
}

/** 解析段落音频状态 */
function parseSegmentStatuses(res: unknown): SegmentStatus[] {
  const payload = payloadOf(res)
  const list = Array.isArray(payload) ? payload : []
  return list.map((item, index) => {
    const raw = (item ?? {}) as Record<string, unknown>
    return {
      index: typeof raw.index === 'number' ? raw.index : index,
      type: typeof raw.type === 'string' ? raw.type : '',
      speaker: typeof raw.speaker === 'string' ? raw.speaker : '',
      has_audio: raw.has_audio === true,
      duration_sec: typeof raw.duration_sec === 'number' ? raw.duration_sec : null,
      text_preview: typeof raw.text_preview === 'string' ? raw.text_preview : '',
    }
  })
}

/** 读取当前主题下的波形颜色（canvas 需要具体色值，不能直接使用 CSS 变量） */
function readWaveColors() {
  const styles = getComputedStyle(document.documentElement)
  return {
    wave: styles.getPropertyValue('--el-border-color-darker').trim() || '#c0c4cc',
    progress: styles.getPropertyValue('--el-color-primary').trim() || '#409eff',
  }
}

/** 设置段落 DOM 引用 */
function setSegmentRef(el: HTMLElement | null, index: number) {
  if (el) {
    segmentRefs.value[index] = el
  }
}

/** 根据播放时间计算当前段落索引 */
function computeSegmentIndex(time: number): number {
  if (segmentDurationRatios.length === 0 || duration.value <= 0) return -1

  const ratio = time / duration.value
  let cumulative = 0
  for (let index = 0; index < segmentDurationRatios.length; index++) {
    cumulative += segmentDurationRatios[index]
    if (ratio < cumulative) {
      return index
    }
  }
  return segmentDurationRatios.length - 1
}

/** 滚动阅读面板到当前段落 */
function scrollToActiveSegment() {
  if (!showReadingMode.value || !readingPanelRef.value) return

  const activeEl = segmentRefs.value[currentSegmentIndex.value]
  if (!activeEl) return

  const container = readingPanelRef.value
  const elTop = activeEl.offsetTop - container.offsetTop
  const scrollTop = container.scrollTop
  const containerHeight = container.clientHeight

  // 仅在段落不在可视区域时滚动
  if (elTop < scrollTop || elTop > scrollTop + containerHeight - 80) {
    container.scrollTo({
      top: elTop - containerHeight / 3,
      behavior: 'smooth',
    })
  }
}

/** 初始化波形 */
function initWaveform() {
  if (!waveformRef.value) return

  const colors = readWaveColors()
  wavesurfer = WaveSurfer.create({
    container: waveformRef.value,
    waveColor: colors.wave,
    progressColor: colors.progress,
    cursorColor: colors.progress,
    barWidth: 2,
    barGap: 1,
    barRadius: 2,
    height: 100,
    normalize: true,
    fetchParams: {
      headers: {
        Authorization: `Bearer ${localStorage.getItem('token')}`,
      },
    },
  })

  wavesurfer.on('ready', () => {
    duration.value = wavesurfer!.getDuration()
    loading.value = false
    computeDurationRatios()
  })

  wavesurfer.on('audioprocess', () => {
    currentTime.value = wavesurfer!.getCurrentTime()
    seekValue.value = currentTime.value
    updateCurrentSegment()
  })

  wavesurfer.on('seeking', () => {
    currentTime.value = wavesurfer!.getCurrentTime()
    seekValue.value = currentTime.value
    updateCurrentSegment()
  })

  wavesurfer.on('finish', () => {
    playing.value = false
    // 自动播放下一章
    if (currentChapter.value < chapters.value.length) {
      switchChapter(currentChapter.value + 1)
    }
  })

  // 音频加载失败（如章节尚未合成）：结束加载态并给出重试入口
  wavesurfer.on('error', () => {
    loading.value = false
    playing.value = false
    audioError.value = true
    ElMessage.error('音频加载失败，该章节可能尚未完成合成')
  })
}

/** 计算各段落时长占比 */
function computeDurationRatios() {
  const segments = synthesisSegments.value
  if (segments.length === 0) {
    segmentDurationRatios = []
    return
  }

  // 优先使用明确的时间信息
  const hasTiming = segments.some((seg) => seg.start_time != null && seg.end_time != null)
  if (hasTiming && duration.value > 0) {
    segmentDurationRatios = segments.map((seg) => {
      if (seg.start_time != null && seg.end_time != null) {
        return (seg.end_time - seg.start_time) / duration.value
      }
      return 1 / segments.length
    })
    return
  }

  // 按文本长度比例分配
  const totalLength = segments.reduce((sum, seg) => sum + (seg.text?.length || 0), 0) || 1
  segmentDurationRatios = segments.map((seg) => (seg.text?.length || 0) / totalLength)
}

/** 更新当前高亮段落 */
function updateCurrentSegment() {
  const newIndex = computeSegmentIndex(currentTime.value)
  if (newIndex !== currentSegmentIndex.value) {
    currentSegmentIndex.value = newIndex
    scrollToActiveSegment()
  }
}

/** 加载音频 */
function loadAudio() {
  if (!wavesurfer) return

  loading.value = true
  audioError.value = false
  playing.value = false
  currentTime.value = 0
  seekValue.value = 0
  duration.value = 0
  currentSegmentIndex.value = -1
  const audioUrl = getChapterAudio(novelId, currentChapter.value)
  wavesurfer.load(audioUrl)
}

/** 加载结构化文本 */
async function loadSynthesisJson() {
  synthesisLoading.value = true
  synthesisSegments.value = []
  try {
    const res = await getSynthesisJson(novelId, currentChapter.value)
    synthesisSegments.value = parseSegments(res)
  } catch {
    // 结构化数据可能尚未生成，忽略错误
  } finally {
    synthesisLoading.value = false
  }
}

/** 加载段落状态 */
async function loadSegments() {
  segmentsLoading.value = true
  segmentStatuses.value = []
  try {
    const res = await getSegments(novelId, currentChapter.value)
    segmentStatuses.value = parseSegmentStatuses(res)
  } catch {
    // 段落数据可能尚未生成，忽略错误
  } finally {
    segmentsLoading.value = false
  }
}

/** 切换播放/暂停 */
async function togglePlay() {
  if (!wavesurfer) return
  try {
    await wavesurfer.playPause()
    playing.value = wavesurfer.isPlaying()
  } catch {
    playing.value = false
    ElMessage.warning('播放失败，请重试')
  }
}

/** 后退 10 秒 */
function skipBackward() {
  if (!wavesurfer) return
  wavesurfer.skip(-10)
}

/** 前进 10 秒 */
function skipForward() {
  if (!wavesurfer) return
  wavesurfer.skip(10)
}

/** 拖动进度条 */
function handleSeek(value: number) {
  if (!wavesurfer || duration.value <= 0) return
  wavesurfer.seekTo(value / duration.value)
}

/** 音量变化 */
function handleVolumeChange(value: number) {
  if (!wavesurfer) return
  wavesurfer.setVolume(value / 100)
  muted.value = value === 0
}

/** 切换静音 */
function toggleMute() {
  if (!wavesurfer) return
  muted.value = !muted.value
  wavesurfer.setMuted(muted.value)
}

/** 播放速度变化 */
function handleRateChange(rate: number) {
  if (!wavesurfer) return
  wavesurfer.setPlaybackRate(rate)
}

/** 切换章节 */
function switchChapter(chapter: number) {
  if (chapter < 1 || chapter > chapters.value.length) return
  currentChapter.value = chapter
  router.replace(`/player/${novelId}/${chapter}`)
  loadAudio()
  loadSynthesisJson()
  loadSegments()
}

/** 跳转到指定段落 */
function jumpToSegment(index: number) {
  if (!wavesurfer || duration.value <= 0) return

  // 根据段落索引计算跳转时间
  let targetTime = 0
  for (let i = 0; i < index; i++) {
    targetTime += (segmentDurationRatios[i] ?? 0) * duration.value
  }

  wavesurfer.seekTo(targetTime / duration.value)
  currentSegmentIndex.value = index

  if (!playing.value) {
    wavesurfer.play()
    playing.value = true
  }
}

/** 下载处理（带认证头） */
async function handleDownload(command: string) {
  let url = ''
  let filename = ''

  switch (command) {
    case 'wav': {
      url = getAudio(novelId, currentChapter.value)
      filename = `${novel.value?.title || 'novel'}_第${currentChapter.value}章.wav`
      break
    }
    case 'mp3': {
      url = `${getAudio(novelId, currentChapter.value)}?format=mp3`
      filename = `${novel.value?.title || 'novel'}_第${currentChapter.value}章.mp3`
      break
    }
    case 'full': {
      url = getFullAudioUrl(novelId)
      filename = `${novel.value?.title || 'novel'}_全本.wav`
      break
    }
  }

  if (!url) return

  downloading.value = true
  try {
    const token = localStorage.getItem('token')
    const res = await fetch(url, {
      headers: { Authorization: `Bearer ${token}` },
    })
    if (!res.ok) throw new Error(`下载失败（HTTP ${res.status}）`)
    const blob = await res.blob()
    const blobUrl = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = blobUrl
    link.download = filename
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    // 延迟释放，确保浏览器已开始读取下载内容
    window.setTimeout(() => URL.revokeObjectURL(blobUrl), 1000)
    ElMessage.success('下载已开始')
  } catch (err) {
    // 这里是裸 fetch，不经过 axios 拦截器，没有全局提示，必须自己提示
    ElMessage.error(err instanceof Error ? err.message : '下载失败，请重试')
  } finally {
    downloading.value = false
  }
}

/** 格式化时间 */
function formatTime(seconds: number) {
  const min = Math.floor(seconds / 60)
  const sec = Math.floor(seconds % 60)
  return `${min.toString().padStart(2, '0')}:${sec.toString().padStart(2, '0')}`
}

/** 快捷键处理 */
function handleKeydown(event: KeyboardEvent) {
  // 避免在输入框内触发
  if (event.target instanceof HTMLInputElement || event.target instanceof HTMLTextAreaElement) return

  switch (event.code) {
    case 'Space':
      event.preventDefault()
      togglePlay()
      break
    case 'ArrowLeft':
      event.preventDefault()
      skipBackward()
      break
    case 'ArrowRight':
      event.preventDefault()
      skipForward()
      break
    case 'ArrowUp':
      event.preventDefault()
      if (currentChapter.value > 1) switchChapter(currentChapter.value - 1)
      break
    case 'ArrowDown':
      event.preventDefault()
      if (currentChapter.value < chapters.value.length) switchChapter(currentChapter.value + 1)
      break
  }
}

// 主题切换时同步波形颜色（canvas 无法直接使用 CSS 变量）
watch(
  () => themeStore.isDark,
  () => {
    const colors = readWaveColors()
    wavesurfer?.setOptions({
      waveColor: colors.wave,
      progressColor: colors.progress,
      cursorColor: colors.progress,
    })
  }
)

// 监听阅读模式切换，重新计算段落比例
watch(showReadingMode, async (visible) => {
  if (visible && synthesisSegments.value.length === 0) {
    await loadSynthesisJson()
    computeDurationRatios()
    segmentRefs.value = []
  }
})

onMounted(async () => {
  try {
    const [novelRes, chaptersRes] = await Promise.all([
      getNovelDetail(novelId),
      getChapterList(novelId),
    ])
    novel.value = parseNovel(novelRes)
    chapters.value = parseChapters(chaptersRes)
  } catch (error) {
    // 拦截器已提示过的错误不再重复弹窗
    if (!isHandledError(error)) {
      ElMessage.error('加载小说信息失败，请重试')
    }
  }

  await nextTick()
  initWaveform()
  loadAudio()

  // 并行加载阅读数据
  loadSynthesisJson()
  loadSegments()

  document.addEventListener('keydown', handleKeydown)
})

onUnmounted(() => {
  document.removeEventListener('keydown', handleKeydown)
  if (wavesurfer) {
    wavesurfer.destroy()
  }
})
</script>

<style lang="scss" scoped>
.player-page {
  min-height: 100vh;
  background: var(--bg-color, #f5f7fa);
  transition: background-color 0.3s;

  // 段落高亮 / 波形遮罩的半透明底色（随主题切换）
  --segment-hover-bg: rgba(64, 158, 255, 0.06);
  --segment-active-bg: rgba(64, 158, 255, 0.12);
  --wave-loading-bg: rgba(255, 255, 255, 0.85);
}

html.dark .player-page {
  --segment-hover-bg: rgba(64, 158, 255, 0.14);
  --segment-active-bg: rgba(64, 158, 255, 0.2);
  --wave-loading-bg: rgba(29, 30, 31, 0.85);
}

.player-content {
  max-width: 1600px;
  margin: 0 auto;
  padding: 24px;
}

// 顶部导航
.top-nav {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 16px;
}

.page-title {
  font-size: 18px;
  font-weight: 600;
  color: var(--text-primary, #303133);
}

.chapter-nav {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-left: auto;
}

.nav-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

// 阅读模式
.reading-card {
  height: calc(100vh - 180px);
  display: flex;
  flex-direction: column;

  :deep(.el-card__body) {
    flex: 1;
    overflow: hidden;
    padding: 0;
  }
}

.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.reading-loading {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8px;
  height: 200px;
  color: var(--text-secondary, #909399);
}

.reading-empty {
  padding: 40px 0;
}

.reading-body {
  height: 100%;
  overflow-y: auto;
  padding: 16px 20px;
  line-height: 2;
  font-size: 16px;
  color: var(--text-primary, #303133);
}

.reading-segment {
  padding: 6px 8px;
  border-radius: 6px;
  cursor: pointer;
  transition: background-color 0.2s, border-left-color 0.2s;
  border-left: 3px solid transparent;
  margin-bottom: 4px;

  &:hover {
    background: var(--segment-hover-bg);
  }

  &.active {
    background: var(--segment-active-bg);
    border-left-color: var(--el-color-primary);
  }

  // 对话段落样式
  &.speaker-dialogue {
    .segment-speaker {
      color: var(--el-color-primary);
      font-weight: 600;
    }
  }

  // 旁白段落样式
  &.speaker-narrator {
    color: var(--text-regular, #606266);
  }
}

.segment-speaker {
  font-weight: 500;
  margin-right: 4px;
}

.segment-text {
  word-break: break-all;
}

// 播放器
.waveform-container {
  position: relative;
  min-height: 100px;
  background: var(--el-fill-color-lighter);
  border-radius: 8px;
  overflow: hidden;
  transition: background-color 0.3s;
}

.waveform-loading {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8px;
  background: var(--wave-loading-bg);
  color: var(--text-secondary, #999);
}

.player-controls {
  margin-top: 20px;
}

.control-buttons {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 16px;
  margin-bottom: 16px;
}

.control-info {
  display: flex;
  align-items: center;

  .time {
    font-size: 13px;
    color: var(--text-secondary, #909399);
    min-width: 48px;
    text-align: center;
    font-variant-numeric: tabular-nums;
  }
}

.control-extra {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 12px;
}

.volume-control {
  display: flex;
  align-items: center;
  gap: 8px;
  color: var(--text-regular, #606266);
}

// 段落列表卡片
.segment-card {
  margin-top: 16px;

  :deep(.el-card__header) {
    padding: 12px 20px;
  }
}

.segment-loading {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 24px;
  color: var(--text-secondary, #909399);
}

.segment-empty {
  padding: 16px 0;
}

.segment-list {
  max-height: 360px;
  overflow-y: auto;
}

.segment-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 8px;
  border-radius: 6px;
  cursor: pointer;
  transition: background-color 0.2s;
  border-bottom: 1px solid var(--border-color);

  &:last-child {
    border-bottom: none;
  }

  &:hover {
    background: var(--el-fill-color-light);
  }

  &.active {
    background: var(--segment-hover-bg);
  }

  &.completed .segment-index {
    color: var(--el-color-success);
  }

  &.pending .segment-index {
    color: var(--el-color-info);
  }
}

.segment-index {
  width: 28px;
  height: 28px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  font-weight: 600;
  background: var(--el-fill-color);
  flex-shrink: 0;
}

.segment-item.active .segment-index {
  background: var(--el-color-primary);
  color: var(--el-color-white);
}

.segment-info {
  flex: 1;
  min-width: 0;
}

.segment-meta {
  display: flex;
  align-items: center;
  gap: 8px;
}

.segment-preview {
  font-size: 13px;
  color: var(--text-secondary, #909399);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  flex: 1;
  min-width: 0;
}

.segment-duration {
  font-size: 12px;
  color: var(--text-secondary, #909399);
  font-variant-numeric: tabular-nums;
  flex-shrink: 0;
}

.segment-status {
  flex-shrink: 0;
  font-size: 18px;
}

// 暗色模式适配（高亮底色由 .player-page 上的 CSS 变量统一控制）
</style>
