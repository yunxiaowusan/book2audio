<template>
  <div class="synthesis-page">
    <Header />

    <div v-loading="loading" class="synthesis-content">
      <el-page-header @back="$router.back()">
        <template #content>
          <span class="page-title">{{ novel?.title || '语音合成' }}</span>
        </template>
      </el-page-header>

      <div v-if="loadError" class="load-error">
        <el-alert
          type="error"
          title="数据加载失败"
          description="请检查网络连接后重试"
          show-icon
          :closable="false"
        />
        <el-button type="primary" :loading="loading" @click="loadData">重试</el-button>
      </div>

      <el-row :gutter="24" style="margin-top: 24px">
        <!-- 左侧：控制面板 -->
        <el-col :span="8">
          <!-- 人物分析控制面板 -->
          <el-card shadow="hover" class="control-card">
            <template #header>
              <span>人物分析</span>
            </template>

            <div class="control-actions">
              <el-button
                type="primary"
                size="large"
                :loading="analyzing"
                :disabled="analyzeStatus.status === 'running'"
                @click="handleAnalyze"
              >
                <el-icon><MagicStick /></el-icon>
                {{ analyzeStatus.status === 'running' ? '分析进行中...' : '开始 AI 人物分析' }}
              </el-button>
            </div>

            <!-- 分析进度 -->
            <div v-if="analyzeStatus.status" class="analyze-progress">
              <el-progress
                :percentage="analyzeStatus.progress || 0"
                :status="analyzeStatus.status === 'completed' ? 'success' : analyzeStatus.status === 'failed' ? 'exception' : undefined"
                :stroke-width="10"
              />
              <div class="progress-detail">
                <el-tag
                  :type="analyzeStatus.status === 'completed' ? 'success' : analyzeStatus.status === 'failed' ? 'danger' : 'warning'"
                  size="small"
                >
                  {{ getAnalyzeStatusText(analyzeStatus.status) }}
                </el-tag>
                <span class="progress-message">{{ analyzeStatus.current_step || analyzeStatus.error || '' }}</span>
              </div>
            </div>
          </el-card>

          <!-- 一键合成 -->
          <el-card shadow="hover" style="margin-top: 16px">
            <template #header>
              <span>自动合成</span>
            </template>

            <el-button
              type="success"
              size="large"
              :loading="synthesizing"
              style="width: 100%"
              @click="handleAutoSynthesize"
            >
              <el-icon><VideoPlay /></el-icon>
              一键合成全部
            </el-button>

            <div v-if="synthesizing" class="synthesis-progress">
              <el-progress
                :percentage="autoSynthesizeStatus.progress || 0"
                :status="autoSynthesizeStatus.progress === 100 ? 'success' : undefined"
              />
              <p class="progress-text">{{ autoSynthesizeStatus.current_step || autoSynthesizeStatus.error || '处理中...' }}</p>
            </div>
          </el-card>

          <!-- 音色管理 -->
          <el-card shadow="hover" style="margin-top: 16px">
            <template #header>
              <span>音色管理</span>
            </template>

            <div class="voice-actions">
              <el-button :loading="designingVoices" @click="handleDesignVoices">
                <el-icon><Brush /></el-icon>
                AI 设计自定义音色
              </el-button>
              <el-button @click="refreshVoices">
                <el-icon><Refresh /></el-icon>
                刷新音色列表
              </el-button>
            </div>

            <div v-if="designVoicesStatus.status" class="design-progress">
              <el-progress
                :percentage="designVoicesStatus.progress || 0"
                :status="designVoicesStatus.status === 'completed' ? 'success' : undefined"
                :stroke-width="6"
              />
              <span class="progress-text">{{ designVoicesStatus.current_step || designVoicesStatus.error || '' }}</span>
            </div>

            <div class="voice-stats">
              <el-statistic title="可用音色" :value="voices.length" />
            </div>
          </el-card>
        </el-col>

        <!-- 右侧：人物列表 + 验证问题 -->
        <el-col :span="16">
          <!-- 旁白音色（置顶，全书统一） -->
          <el-card shadow="hover" class="narration-card">
            <template #header>
              <div class="card-header">
                <span class="narration-title">
                  <el-icon><Microphone /></el-icon>
                  旁白音色
                  <el-tag type="info" size="small" effect="plain">整本书统一</el-tag>
                </span>
                <span class="narration-tip">所有非对话段落（场景、动作、心理活动等）都使用这个音色</span>
              </div>
            </template>

            <div class="narration-control">
              <el-select
                v-model="narrationVoiceId"
                placeholder="选择旁白音色"
                filterable
                :loading="savingNarration"
                @change="handleNarrationVoiceChange"
                style="width: 360px"
              >
                <el-option
                  v-for="voice in narrationVoices"
                  :key="voice.id"
                  :label="voice.name"
                  :value="voice.id"
                >
                  <div style="display: flex; justify-content: space-between; align-items: center">
                    <span>{{ voice.name }}</span>
                    <el-tag v-if="voice.gender" size="small" type="info" effect="plain">{{ voice.gender === 'male' ? '男' : voice.gender === 'female' ? '女' : '?' }}</el-tag>
                  </div>
                </el-option>
              </el-select>

              <el-button
                v-if="narrationVoiceId"
                :icon="VideoPlay"
                @click="previewNarration"
                :loading="previewing"
                style="margin-left: 12px"
              >
                试听
              </el-button>

              <span v-if="savingNarration" class="narration-status">
                <el-icon class="is-loading"><Loading /></el-icon>
                保存中...
              </span>
              <span v-else-if="narrationVoiceId" class="narration-status narration-status--ok">
                <el-icon><Check /></el-icon>
                当前：{{ getNarrationVoiceName(narrationVoiceId) }}
              </span>
            </div>
          </el-card>

          <!-- 人物列表 -->
          <el-card shadow="hover" class="characters-card" style="margin-top: 16px">
            <template #header>
              <div class="card-header">
                <span>人物列表</span>
                <div class="card-header-actions">
                  <el-tag type="info" size="small">共 {{ characters.length }} 个角色</el-tag>
                  <el-button
                    type="primary"
                    size="small"
                    :loading="saving"
                    :disabled="!modified"
                    @click="handleSaveCharacters"
                  >
                    <el-icon><Check /></el-icon>
                    {{ modified ? '保存修改' : '已保存' }}
                  </el-button>
                </div>
              </div>
            </template>

            <div v-if="characters.length === 0" class="empty-tip">
              <el-empty description="暂无人物数据，请先进行 AI 分析" :image-size="80" />
            </div>

            <el-table v-else :data="characters" style="width: 100%" max-height="500">
              <el-table-column label="人物名称" min-width="140">
                <template #default="{ row }">
                  <el-input
                    v-model="row.main_name"
                    size="small"
                    placeholder="人物名称"
                    @change="markModified"
                  />
                </template>
              </el-table-column>

              <el-table-column label="角色类型" width="100" align="center">
                <template #default="{ row }">
                  <el-tag :type="row.role_type === 'narrator' ? 'info' : 'primary'" size="small">
                    {{ row.role_type === 'narrator' ? '旁白' : '角色' }}
                  </el-tag>
                </template>
              </el-table-column>

              <el-table-column label="音色分配" min-width="200">
                <template #default="{ row }">
                  <el-select
                    v-model="row.voice_id"
                    placeholder="选择音色"
                    size="small"
                    filterable
                    style="width: 100%"
                    @change="markModified"
                  >
                    <el-option-group label="首选音色">
                      <el-option
                        v-if="row.voice_id"
                        :key="row.voice_id"
                        :label="getVoiceName(row.voice_id)"
                        :value="row.voice_id"
                      />
                    </el-option-group>
                    <el-option-group label="备选音色" v-if="row.alternative_voice_id">
                      <el-option
                        :key="row.alternative_voice_id"
                        :label="getVoiceName(row.alternative_voice_id)"
                        :value="row.alternative_voice_id"
                      />
                    </el-option-group>
                    <el-option-group label="全部音色">
                      <el-option
                        v-for="voice in voices"
                        :key="voice.id"
                        :label="voice.name"
                        :value="voice.id"
                      />
                    </el-option-group>
                  </el-select>
                </template>
              </el-table-column>

              <el-table-column label="描述" min-width="160">
                <template #default="{ row }">
                  <el-tooltip :content="row.description" placement="top" :disabled="!row.description">
                    <span class="char-description">{{ row.description || '-' }}</span>
                  </el-tooltip>
                </template>
              </el-table-column>
            </el-table>
          </el-card>

          <!-- 验证问题面板 -->
          <el-card shadow="hover" style="margin-top: 16px" class="issues-card">
            <template #header>
              <div class="card-header">
                <span>验证问题</span>
                <el-tag :type="verificationIssues.length > 0 ? 'warning' : 'success'" size="small">
                  {{ verificationIssues.length > 0 ? `${verificationIssues.length} 个问题` : '无问题' }}
                </el-tag>
              </div>
            </template>

            <div v-if="verificationIssues.length === 0" class="empty-tip">
              <el-empty description="暂无验证问题" :image-size="60" />
            </div>

            <div v-else class="issues-list">
              <div v-for="(issue, index) in verificationIssues" :key="index" class="issue-item">
                <div class="issue-header">
                  <el-tag
                    :type="getIssueType(issue.severity || issue.type)"
                    size="small"
                  >
                    {{ issue.type || '未知' }}
                  </el-tag>
                  <span class="issue-character" v-if="issue.character">角色: {{ issue.character }}</span>
                </div>
                <p class="issue-message">{{ issue.message || issue.description || JSON.stringify(issue) }}</p>
              </div>
            </div>
          </el-card>

          <!-- 章节列表 -->
          <el-card shadow="hover" style="margin-top: 16px">
            <template #header>
              <div class="card-header">
                <span>章节列表</span>
                <el-tag type="info">共 {{ chapters.length }} 章</el-tag>
              </div>
            </template>

            <el-table v-loading="loading" :data="chapters" style="width: 100%" max-height="400">
              <el-table-column prop="id" label="章节" width="80" align="center" />
              <el-table-column prop="title" label="标题" min-width="200" />
              <el-table-column prop="status" label="状态" width="120" align="center">
                <template #default="{ row }">
                  <el-tag :type="getStatusType(row.status)" size="small">
                    {{ getStatusText(row.status) }}
                  </el-tag>
                </template>
              </el-table-column>
              <el-table-column label="操作" width="200" align="center">
                <template #default="{ row }">
                  <el-button text type="primary" size="small" :loading="row.structuring"
                    @click="handleStructure(row)">
                    结构化
                  </el-button>
                  <el-button text type="success" size="small" :loading="row.synthesizing"
                    @click="handleSynthesize(row)">
                    合成
                  </el-button>
                  <el-button text size="small" @click="$router.push(`/player/${novelId}/${row.id}`)">
                    播放
                  </el-button>
                </template>
              </el-table-column>

              <template #empty>
                <el-empty description="暂无章节数据" :image-size="80" />
              </template>
            </el-table>
          </el-card>
        </el-col>
      </el-row>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Microphone, VideoPlay, Loading } from '@element-plus/icons-vue'
import Header from '@/components/Header.vue'
import {
  getNovelDetail,
  getChapterList,
  getCharacters,
  updateCharacters,
  startAnalyze,
  getAnalyzeStatus,
  getVoices,
  getNarrationVoices,
  updateNarrationVoice,
  getVerificationIssues,
  designVoices,
  getDesignVoicesStatus,
  startAutoSynthesize,
  getAutoSynthesizeStatus,
  startChapterTTS,
  startStructure,
} from '@/api/novel'
import { isHandledError } from '@/api/request'

const route = useRoute()
const novelId = route.params.id as string

/** 任务状态（对应后端 TaskStatus） */
type TaskStatus = {
  status: string
  progress: number
  current_step: string
  error?: string
}

/** 小说信息 */
type NovelInfo = {
  id: string
  title: string
  status: string
  chapter_count: number
  narration_voice_id: string
  create_datetime: string
}

/** 章节数据 */
type ChapterItem = {
  id: number
  title: string
  structuring: boolean
  synthesizing: boolean
}

/** 人物数据（后端字段名：main_name / role_type / voice_id） */
type CharacterItem = {
  main_name: string
  description: string
  gender: number
  role_type: string
  voice_id: string
  alternative_voice_id: string
  custom_voice_id: string
  other_names: string[]
  age_group: string
  voice_prompt: string
}

/** 音色数据 */
type VoiceItem = {
  id: string
  name: string
  description: string
  tags: string[]
  gender: string
  age: string
  language: string
  style: string
}

/** 验证问题 */
type VerificationIssue = {
  type?: string
  severity?: string
  character?: string
  message?: string
  description?: string
}

// 基础数据
const novel = ref<NovelInfo | null>(null)
const chapters = ref<ChapterItem[]>([])
const characters = ref<CharacterItem[]>([])
const voices = ref<VoiceItem[]>([])
const narrationVoices = ref<VoiceItem[]>([])  // 旁白音色池
const narrationVoiceId = ref<string>('')      // 当前选中的旁白
const savedNarrationVoiceId = ref<string>('')  // 上次保存成功的旁白音色
const savingNarration = ref(false)            // 旁白音色保存中
const previewing = ref(false)                 // 试听中
const verificationIssues = ref<VerificationIssue[]>([])

// 状态控制
const loading = ref(false)
const loadError = ref(false)
const analyzing = ref(false)
const synthesizing = ref(false)
const saving = ref(false)
const designingVoices = ref(false)
const modified = ref(false)

// 进度状态
const analyzeStatus = ref<TaskStatus>({ status: '', progress: 0, current_step: '' })
const autoSynthesizeStatus = ref<TaskStatus>({ status: '', progress: 0, current_step: '' })
const designVoicesStatus = ref<TaskStatus>({ status: '', progress: 0, current_step: '' })

// 定时器
let analyzeTimer: ReturnType<typeof setInterval> | null = null
let autoTimer: ReturnType<typeof setInterval> | null = null
let designTimer: ReturnType<typeof setInterval> | null = null

/** 轮询连续失败上限（超过后停止轮询，避免无限请求） */
const MAX_POLL_FAILURES = 5

/** 当前轮询连续失败次数 */
let pollFailures = 0

/** 获取分析状态文本 */
function getAnalyzeStatusText(status: string) {
  const map: Record<string, string> = {
    pending: '等待开始',
    running: '分析中',
    completed: '已完成',
    failed: '失败',
    not_started: '未开始',
    idle: '未开始',
  }
  return map[status] || status || '未开始'
}

/** 获取章节状态类型 */
function getStatusType(status: string) {
  const map: Record<string, string> = {
    pending: 'info',
    structuring: 'warning',
    structured: 'success',
    synthesizing: 'warning',
    completed: 'success',
    failed: 'danger',
  }
  return (map[status] || 'info') as 'info' | 'warning' | 'success' | 'danger'
}

/** 获取章节状态文本 */
function getStatusText(status: string) {
  const map: Record<string, string> = {
    pending: '待处理',
    structuring: '结构化中',
    structured: '已结构化',
    synthesizing: '合成中',
    completed: '已完成',
    failed: '失败',
  }
  return map[status] || status
}

/** 获取问题类型样式 */
function getIssueType(type?: string) {
  const map: Record<string, string> = {
    error: 'danger',
    warning: 'warning',
    info: 'info',
    missing_voice: 'warning',
    duplicate_character: 'danger',
    low_confidence: 'warning',
  }
  return (map[type || ''] || 'info') as 'danger' | 'warning' | 'info'
}

/** 获取音色名称 */
function getVoiceName(voiceId: string) {
  const voice = voices.value.find((v) => v.id === voiceId)
  return voice ? voice.name : voiceId
}

/** 从响应中提取业务数据（兼容裸数据与 { data: ... } 包络） */
function payloadOf(res: unknown): unknown {
  if (res && typeof res === 'object' && !Array.isArray(res) && 'data' in res) {
    return (res as { data: unknown }).data
  }
  return res
}

/** 解析任务状态 */
function parseTaskStatus(res: unknown): TaskStatus {
  const payload = payloadOf(res)
  const raw = (payload && typeof payload === 'object' ? payload : {}) as Record<string, unknown>
  return {
    status: typeof raw.status === 'string' ? raw.status : '',
    progress: typeof raw.progress === 'number' ? raw.progress : 0,
    current_step: typeof raw.current_step === 'string' ? raw.current_step : '',
    error: typeof raw.error === 'string' ? raw.error : '',
  }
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
    status: typeof raw.status === 'string' ? raw.status : '',
    chapter_count: typeof raw.chapter_count === 'number' ? raw.chapter_count : 0,
    narration_voice_id: typeof raw.narration_voice_id === 'string' ? raw.narration_voice_id : '',
    create_datetime: typeof raw.create_datetime === 'string' ? raw.create_datetime : '',
  }
}

/** 解析章节列表 */
function parseChapters(res: unknown): ChapterItem[] {
  const payload = payloadOf(res)
  const list = Array.isArray(payload) ? payload : []
  return list
    .map((item) => {
      const raw = (item ?? {}) as Record<string, unknown>
      const id = typeof raw.id === 'number' ? raw.id : Number(raw.id)
      return {
        id: Number.isFinite(id) ? id : 0,
        title: typeof raw.title === 'string' ? raw.title : '',
        structuring: false,
        synthesizing: false,
      }
    })
    .filter((chapter) => chapter.id > 0)
}

/** 解析人物列表（后端返回 main_name / role_type / voice_id 等字段） */
function parseCharacters(res: unknown): CharacterItem[] {
  const payload = payloadOf(res)
  const list = Array.isArray(payload)
    ? payload
    : payload &&
        typeof payload === 'object' &&
        Array.isArray((payload as { characters?: unknown }).characters)
      ? (payload as { characters: unknown[] }).characters
      : []

  return list
    .map((item) => {
      const raw = (item ?? {}) as Record<string, unknown>
      return {
        main_name:
          typeof raw.main_name === 'string'
            ? raw.main_name
            : typeof raw.name === 'string'
              ? raw.name
              : '',
        description: typeof raw.description === 'string' ? raw.description : '',
        gender: typeof raw.gender === 'number' ? raw.gender : 2,
        role_type: typeof raw.role_type === 'string' ? raw.role_type : 'character',
        voice_id: typeof raw.voice_id === 'string' ? raw.voice_id : '',
        alternative_voice_id:
          typeof raw.alternative_voice_id === 'string' ? raw.alternative_voice_id : '',
        custom_voice_id: typeof raw.custom_voice_id === 'string' ? raw.custom_voice_id : '',
        other_names: Array.isArray(raw.other_names)
          ? raw.other_names.filter((name): name is string => typeof name === 'string')
          : [],
        age_group: typeof raw.age_group === 'string' ? raw.age_group : 'unknown',
        voice_prompt: typeof raw.voice_prompt === 'string' ? raw.voice_prompt : '',
      }
    })
    .filter((character) => !!character.main_name)
}

/** 解析音色列表 */
function parseVoices(res: unknown): VoiceItem[] {
  const payload = payloadOf(res)
  const list = Array.isArray(payload)
    ? payload
    : payload &&
        typeof payload === 'object' &&
        Array.isArray((payload as { voices?: unknown }).voices)
      ? (payload as { voices: unknown[] }).voices
      : []

  return list
    .map((item) => {
      const raw = (item ?? {}) as Record<string, unknown>
      if (typeof raw.id !== 'string' || typeof raw.name !== 'string') return null
      return {
        id: raw.id,
        name: raw.name,
        description: typeof raw.description === 'string' ? raw.description : '',
        tags: Array.isArray(raw.tags)
          ? raw.tags.filter((tag): tag is string => typeof tag === 'string')
          : [],
        gender: typeof raw.gender === 'string' ? raw.gender : 'unknown',
        age: typeof raw.age === 'string' ? raw.age : 'unknown',
        language: typeof raw.language === 'string' ? raw.language : '',
        style: typeof raw.style === 'string' ? raw.style : '',
      }
    })
    .filter((voice): voice is VoiceItem => voice !== null)
}

/** 解析验证问题列表 */
function parseVerificationIssues(res: unknown): VerificationIssue[] {
  const payload = payloadOf(res)
  const list = Array.isArray(payload) ? payload : []
  return list.map((item) => {
    const raw = (item ?? {}) as Record<string, unknown>
    return {
      type: typeof raw.type === 'string' ? raw.type : '',
      severity: typeof raw.severity === 'string' ? raw.severity : '',
      character: typeof raw.character === 'string' ? raw.character : '',
      message: typeof raw.message === 'string' ? raw.message : '',
      description: typeof raw.description === 'string' ? raw.description : '',
    }
  })
}

/** 标记已修改 */
function markModified() {
  modified.value = true
}

/** 加载数据 */
async function loadData() {
  loading.value = true
  loadError.value = false
  try {
    const [novelRes, chaptersRes, charactersRes, voicesRes, narrationRes] = await Promise.all([
      getNovelDetail(novelId),
      getChapterList(novelId),
      getCharacters(novelId),
      getVoices(),
      getNarrationVoices(),
    ])

    novel.value = parseNovel(novelRes)
    chapters.value = parseChapters(chaptersRes)
    characters.value = parseCharacters(charactersRes)
    voices.value = parseVoices(voicesRes)

    // 旁白音色
    const narrList = parseVoices(narrationRes)
    narrationVoices.value = narrList

    // 优先用 novel 记录的旁白音色；没有则用列表第一个
    const savedNarrationId = novel.value?.narration_voice_id || ''
    savedNarrationVoiceId.value = savedNarrationId
    narrationVoiceId.value = savedNarrationId || narrList[0]?.id || 'audiobook_male_1'
  } catch (error) {
    loadError.value = true
    // 拦截器已提示过的错误不再重复弹窗
    if (!isHandledError(error)) {
      ElMessage.error('加载合成数据失败，请重试')
    }
  } finally {
    loading.value = false
  }
}

/** 仅刷新章节列表（避免整页 loading 闪烁） */
async function reloadChapters() {
  try {
    const res = await getChapterList(novelId)
    chapters.value = parseChapters(res)
  } catch {
    // 章节刷新失败不阻断主流程
  }
}

/** 旁白音色切换（自动保存） */
async function handleNarrationVoiceChange(voiceId: string) {
  // v-model 已先行更新 narrationVoiceId，需与「上次保存成功的值」比较
  if (!voiceId || voiceId === savedNarrationVoiceId.value) return
  savingNarration.value = true
  try {
    await updateNarrationVoice(novelId, voiceId)
    savedNarrationVoiceId.value = voiceId
    narrationVoiceId.value = voiceId
    if (novel.value) {
      novel.value.narration_voice_id = voiceId
    }
    ElMessage.success(`旁白音色已切换为：${getNarrationVoiceName(voiceId)}`)
  } catch (error) {
    // 保存失败时回滚到上次保存成功的音色
    narrationVoiceId.value = savedNarrationVoiceId.value
    // 拦截器已提示过的错误不再重复弹窗
    if (!isHandledError(error)) {
      ElMessage.error('旁白音色保存失败，已恢复原设置')
    }
  } finally {
    savingNarration.value = false
  }
}

/** 获取旁白音色名称（用于下拉显示） */
function getNarrationVoiceName(voiceId: string) {
  const v = narrationVoices.value.find((x) => x.id === voiceId)
  return v?.name || voiceId
}

/** 试听旁白音色（用一段标准小说旁白文本合成） */
async function previewNarration() {
  if (!narrationVoiceId.value) return
  previewing.value = true
  try {
    const { previewVoiceWithText } = await import('@/api/novel')
    const text = '清晨的阳光穿过古老的窗棂，洒在青石板上，微风轻拂过庭院里的桂花树，带来淡淡的花香。'
    const res = await previewVoiceWithText(narrationVoiceId.value, text)
    if (!(res instanceof Blob)) {
      throw new Error('音频响应格式错误')
    }
    const url = URL.createObjectURL(res)
    const audio = new Audio(url)
    audio.onended = () => URL.revokeObjectURL(url)
    audio.onerror = () => URL.revokeObjectURL(url)
    await audio.play()
  } catch (error) {
    // 拦截器已提示过的错误不再重复弹窗
    if (!isHandledError(error)) {
      ElMessage.error('音色试听失败，请稍后重试')
    }
  } finally {
    previewing.value = false
  }
}

/** 加载验证问题 */
async function loadVerificationIssues() {
  try {
    const res = await getVerificationIssues(novelId)
    verificationIssues.value = parseVerificationIssues(res)
  } catch {
    verificationIssues.value = []
  }
}

/** 刷新音色列表 */
async function refreshVoices() {
  try {
    const res = await getVoices()
    voices.value = parseVoices(res)
    ElMessage.success(`已刷新，共 ${voices.value.length} 个音色`)
  } catch (error) {
    // 拦截器已提示过的错误不再重复弹窗
    if (!isHandledError(error)) {
      ElMessage.error('刷新音色列表失败，请重试')
    }
  }
}

/** 启动 AI 分析 */
async function handleAnalyze() {
  analyzing.value = true
  try {
    await startAnalyze(novelId)
    ElMessage.success('人物分析已启动')
    analyzeStatus.value = { status: 'running', progress: 0, current_step: '正在分析...' }
    startPollAnalyzeStatus()
  } catch {
    // 错误已在拦截器中处理
  } finally {
    analyzing.value = false
  }
}

/** 轮询分析状态 */
function startPollAnalyzeStatus() {
  if (analyzeTimer) clearInterval(analyzeTimer)
  pollFailures = 0
  analyzeTimer = setInterval(async () => {
    try {
      const res = await getAnalyzeStatus(novelId)
      const status = parseTaskStatus(res)
      analyzeStatus.value = status
      pollFailures = 0

      if (status.status === 'completed') {
        stopPollAnalyzeStatus()
        ElMessage.success('人物分析完成')
        void loadData()
        void loadVerificationIssues()
      } else if (status.status === 'failed') {
        stopPollAnalyzeStatus()
        ElMessage.error(status.error || '人物分析失败')
      }
    } catch {
      pollFailures++
      if (pollFailures >= MAX_POLL_FAILURES) {
        stopPollAnalyzeStatus()
        // 轮询请求走 silent（拦截器不弹全局提示），这里必须自己提示
        ElMessage.warning('状态查询连续失败，已停止轮询')
      }
    }
  }, 3000)
}

/** 停止分析状态轮询 */
function stopPollAnalyzeStatus() {
  if (analyzeTimer) {
    clearInterval(analyzeTimer)
    analyzeTimer = null
  }
}

/** 启动一键合成 */
async function handleAutoSynthesize() {
  synthesizing.value = true
  try {
    await startAutoSynthesize(novelId)
    ElMessage.success('自动合成已启动')
    startPollAutoSynthesizeStatus()
  } catch (error) {
    synthesizing.value = false
    // 拦截器已提示过的错误不再重复弹窗
    if (!isHandledError(error)) {
      ElMessage.error('自动合成启动失败，请重试')
    }
  }
}

/** 轮询自动合成状态 */
function startPollAutoSynthesizeStatus() {
  if (autoTimer) clearInterval(autoTimer)
  pollFailures = 0
  autoTimer = setInterval(async () => {
    try {
      const res = await getAutoSynthesizeStatus(novelId)
      const status = parseTaskStatus(res)
      autoSynthesizeStatus.value = status
      pollFailures = 0

      if (status.status === 'completed') {
        stopPollAutoSynthesizeStatus()
        synthesizing.value = false
        ElMessage.success('自动合成完成')
        void loadData()
      } else if (status.status === 'failed') {
        stopPollAutoSynthesizeStatus()
        synthesizing.value = false
        ElMessage.error(status.error || '自动合成失败')
      }
    } catch {
      pollFailures++
      if (pollFailures >= MAX_POLL_FAILURES) {
        stopPollAutoSynthesizeStatus()
        synthesizing.value = false
        // 轮询请求走 silent（拦截器不弹全局提示），这里必须自己提示
        ElMessage.warning('状态查询连续失败，已停止轮询')
      }
    }
  }, 3000)
}

/** 停止自动合成轮询 */
function stopPollAutoSynthesizeStatus() {
  if (autoTimer) {
    clearInterval(autoTimer)
    autoTimer = null
  }
}

/** AI 设计自定义音色 */
async function handleDesignVoices() {
  designingVoices.value = true
  try {
    await designVoices(novelId)
    ElMessage.success('音色设计已启动')
    designVoicesStatus.value = { status: 'running', progress: 0, current_step: '正在设计音色...' }
    startPollDesignVoicesStatus()
  } catch {
    // 错误已在拦截器中处理
  } finally {
    designingVoices.value = false
  }
}

/** 轮询音色设计状态 */
function startPollDesignVoicesStatus() {
  if (designTimer) clearInterval(designTimer)
  pollFailures = 0
  designTimer = setInterval(async () => {
    try {
      const res = await getDesignVoicesStatus(novelId)
      const status = parseTaskStatus(res)
      designVoicesStatus.value = status
      pollFailures = 0

      if (status.status === 'completed') {
        stopPollDesignVoicesStatus()
        ElMessage.success('音色设计完成')
        void refreshVoices()
      } else if (status.status === 'failed') {
        stopPollDesignVoicesStatus()
        ElMessage.error(status.error || '音色设计失败')
      }
    } catch {
      pollFailures++
      if (pollFailures >= MAX_POLL_FAILURES) {
        stopPollDesignVoicesStatus()
        // 轮询请求走 silent（拦截器不弹全局提示），这里必须自己提示
        ElMessage.warning('状态查询连续失败，已停止轮询')
      }
    }
  }, 3000)
}

/** 停止音色设计轮询 */
function stopPollDesignVoicesStatus() {
  if (designTimer) {
    clearInterval(designTimer)
    designTimer = null
  }
}

/** 保存人物修改 */
async function handleSaveCharacters() {
  saving.value = true
  try {
    await updateCharacters(novelId, characters.value)
    modified.value = false
    ElMessage.success('保存成功')
  } catch (error) {
    // 拦截器已提示过的错误不再重复弹窗
    if (!isHandledError(error)) {
      ElMessage.error('保存人物修改失败，请重试')
    }
  } finally {
    saving.value = false
  }
}

/** 章节结构化 */
async function handleStructure(chapter: ChapterItem) {
  chapter.structuring = true
  try {
    await startStructure(novelId, chapter.id)
    ElMessage.success(`第 ${chapter.id} 章结构化已启动`)
    await reloadChapters()
  } catch (error) {
    // 拦截器已提示过的错误不再重复弹窗
    if (!isHandledError(error)) {
      ElMessage.error(`第 ${chapter.id} 章结构化启动失败`)
    }
  } finally {
    chapter.structuring = false
  }
}

/** 章节合成 */
async function handleSynthesize(chapter: ChapterItem) {
  chapter.synthesizing = true
  try {
    await startChapterTTS(novelId, chapter.id)
    ElMessage.success(`第 ${chapter.id} 章合成已启动`)
    await reloadChapters()
  } catch (error) {
    // 拦截器已提示过的错误不再重复弹窗
    if (!isHandledError(error)) {
      ElMessage.error(`第 ${chapter.id} 章合成启动失败`)
    }
  } finally {
    chapter.synthesizing = false
  }
}

/** 停止所有轮询 */
function stopAllPolling() {
  stopPollAnalyzeStatus()
  stopPollAutoSynthesizeStatus()
  stopPollDesignVoicesStatus()
}

onMounted(() => {
  void loadData()
  void loadVerificationIssues()
})

onUnmounted(() => {
  stopAllPolling()
})
</script>

<style lang="scss" scoped>
.synthesis-page {
  min-height: 100vh;
  background: var(--bg-color, #f5f7fa);
  transition: background-color 0.3s;
}

.synthesis-content {
  max-width: 1600px;
  margin: 0 auto;
  padding: 24px;
}

.page-title {
  font-size: 18px;
  font-weight: 600;
}

.load-error {
  margin-top: 16px;
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;

  .el-alert {
    flex: 1;
    min-width: 240px;
  }
}

.control-card {
  .control-actions {
    display: flex;
    flex-direction: column;
    gap: 12px;

    .el-button {
      width: 100%;
    }
  }
}

.analyze-progress {
  margin-top: 16px;

  .progress-detail {
    display: flex;
    align-items: center;
    gap: 8px;
    margin-top: 8px;

    .progress-message {
      color: var(--text-regular, #666);
      font-size: 13px;
      flex: 1;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
  }
}

.synthesis-progress {
  margin-top: 16px;

  .progress-text {
    margin-top: 8px;
    color: var(--text-regular, #666);
    font-size: 14px;
    text-align: center;
  }
}

.voice-actions {
  display: flex;
  flex-direction: column;
  gap: 8px;

  .el-button {
    width: 100%;
  }
}

.design-progress {
  margin-top: 12px;

  .progress-text {
    display: block;
    margin-top: 4px;
    color: var(--text-regular, #666);
    font-size: 12px;
  }
}

.voice-stats {
  margin-top: 16px;
  text-align: center;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.card-header-actions {
  display: flex;
  align-items: center;
  gap: 12px;
}

.narration-card {
  border: 1px solid var(--el-color-primary-light-5, #d9ecff);
  background: linear-gradient(135deg, var(--el-color-primary-light-9, #ecf5ff) 0%, var(--el-bg-color) 60%);
}

.narration-title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-weight: 600;
  color: var(--el-color-primary, #409eff);
}

.narration-tip {
  font-size: 12px;
  color: var(--text-secondary, #909399);
  font-weight: normal;
}

.narration-control {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 4px;
}

.narration-status {
  margin-left: 16px;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 13px;
  color: var(--text-secondary, #909399);

  &--ok {
    color: var(--el-color-success, #67c23a);
  }

  .is-loading {
    animation: rotating 2s linear infinite;
  }
}

.empty-tip {
  padding: 20px 0;
}

.char-description {
  display: inline-block;
  max-width: 150px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: var(--text-regular, #666);
  font-size: 13px;
}

.issues-list {
  max-height: 300px;
  overflow-y: auto;
}

.issue-item {
  padding: 12px;
  margin-bottom: 8px;
  background: var(--el-fill-color-light, #fafafa);
  border-radius: 6px;
  border-left: 3px solid var(--el-color-warning);

  &:last-child {
    margin-bottom: 0;
  }

  .issue-header {
    display: flex;
    align-items: center;
    gap: 8px;
    margin-bottom: 6px;

    .issue-character {
      font-size: 13px;
      color: var(--text-regular, #666);
    }
  }

  .issue-message {
    margin: 0;
    font-size: 13px;
    color: var(--text-primary, #333);
    line-height: 1.5;
  }
}

.characters-card,
.issues-card {
  :deep(.el-card__body) {
    padding: 16px;
  }
}
</style>
