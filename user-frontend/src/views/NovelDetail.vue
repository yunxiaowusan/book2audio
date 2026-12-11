<template>
  <div class="novel-detail-page">
    <Header />

    <div class="novel-detail-content" v-loading="loading">
      <el-page-header @back="$router.back()">
        <template #content>
          <span class="page-title">{{ novel?.title || '小说详情' }}</span>
        </template>
      </el-page-header>

      <!-- 加载失败 -->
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
        <!-- 左侧：小说信息 -->
        <el-col :span="8">
          <el-card shadow="hover">
            <div class="novel-info">
              <div class="cover">
                <el-icon :size="64" color="var(--el-text-color-placeholder)"><Document /></el-icon>
              </div>
              <h2>{{ novel?.title }}</h2>
              <p class="author">作者：{{ novel?.author || '未知' }}</p>
              <el-descriptions :column="1" border size="small">
                <el-descriptions-item label="章节数">{{ novel?.chapter_count }}</el-descriptions-item>
                <el-descriptions-item label="状态">
                  <el-tag :type="getStatusType(novel?.status)">{{ getStatusText(novel?.status) }}</el-tag>
                </el-descriptions-item>
                <el-descriptions-item label="上传时间">{{ novel?.create_datetime }}</el-descriptions-item>
              </el-descriptions>

              <div class="actions">
                <el-button type="primary" :disabled="!novel" @click="$router.push(`/synthesis/${novel?.id}`)">
                  进入合成
                </el-button>
                <el-button :disabled="!novel" @click="$router.push(`/player/${novel?.id}/1`)">
                  开始播放
                </el-button>
              </div>
            </div>
          </el-card>

          <!-- 统计概览 -->
          <el-card shadow="hover" style="margin-top: 16px">
            <template #header>
              <span>统计概览</span>
            </template>
            <el-descriptions :column="1" border size="small">
              <el-descriptions-item label="总章节">{{ chapters.length }}</el-descriptions-item>
              <el-descriptions-item label="已结构化">
                <el-tag type="success" size="small">{{ structuredCount }}</el-tag>
              </el-descriptions-item>
              <el-descriptions-item label="已合成">
                <el-tag type="success" size="small">{{ synthesizedCount }}</el-tag>
              </el-descriptions-item>
              <el-descriptions-item label="待处理">
                <el-tag type="info" size="small">{{ pendingCount }}</el-tag>
              </el-descriptions-item>
            </el-descriptions>
          </el-card>
        </el-col>

        <!-- 右侧：章节列表 -->
        <el-col :span="16">
          <el-card shadow="hover">
            <template #header>
              <div class="card-header">
                <span>章节列表</span>
                <el-tag type="info">共 {{ chapters.length }} 章</el-tag>
              </div>
            </template>

            <!-- 章节匹配规则选择器 -->
            <div class="rule-selector">
              <el-select
                v-model="selectedRuleId"
                placeholder="选择章节匹配规则"
                style="width: 200px"
                @change="handleRuleChange"
              >
                <el-option
                  v-for="rule in chapterRules"
                  :key="rule.id"
                  :label="rule.name"
                  :value="rule.id"
                >
                  <div class="rule-option">
                    <span>{{ rule.name }}</span>
                    <span class="rule-desc">{{ rule.description }}</span>
                  </div>
                </el-option>
              </el-select>

              <el-input
                v-model="customPattern"
                placeholder="自定义正则表达式"
                style="width: 250px; margin-left: 12px"
                :disabled="selectedRuleId !== 'custom'"
                clearable
              >
                <template #prepend>正则</template>
              </el-input>

              <el-button
                type="primary"
                :loading="refreshing"
                style="margin-left: 12px"
                @click="refreshChapters"
              >
                <el-icon><Refresh /></el-icon>
                刷新章节
              </el-button>

              <span class="rule-hint">
                规则切换后会自动重新解析章节；自定义正则需填写完整后点击「刷新章节」
              </span>
            </div>

            <!-- 批量操作工具栏 -->
            <div class="batch-toolbar">
              <div class="batch-left">
                <el-checkbox
                  v-model="isAllSelected"
                  :indeterminate="isIndeterminate"
                  @change="handleSelectAll"
                >
                  全选
                </el-checkbox>
                <el-button text size="small" @click="handleInverseSelect">
                  反选
                </el-button>
                <span class="selected-count">
                  已选 <strong>{{ selectedChapters.length }}</strong> 章
                </span>
              </div>
              <div class="batch-right">
                <el-button
                  type="warning"
                  size="small"
                  :disabled="selectedChapters.length === 0"
                  :loading="batchStructuring"
                  @click="handleBatchStructure"
                >
                  批量结构化
                </el-button>
                <el-button
                  type="success"
                  size="small"
                  :disabled="selectedChapters.length === 0"
                  :loading="batchSynthesizing"
                  @click="handleBatchSynthesis"
                >
                  批量合成
                </el-button>
              </div>
            </div>

            <!-- 章节列表表格 -->
            <el-table
              ref="tableRef"
              v-loading="refreshing"
              :data="chapters"
              style="width: 100%"
              max-height="520"
              @selection-change="handleSelectionChange"
              row-key="id"
            >
              <el-table-column type="selection" width="45" align="center" />

              <el-table-column prop="id" label="章节" width="70" align="center" />

              <el-table-column prop="title" label="标题" min-width="200" show-overflow-tooltip />

              <el-table-column label="状态" width="160" align="center">
                <template #default="{ row }">
                  <div class="status-tags">
                    <el-tag
                      v-if="getChapterMeta(row.id)?.structured"
                      type="success"
                      size="small"
                      effect="plain"
                    >
                      已结构化
                    </el-tag>
                    <el-tag
                      v-if="getChapterMeta(row.id)?.synthesized"
                      type="success"
                      size="small"
                    >
                      已合成
                    </el-tag>
                    <el-tag
                      v-if="!getChapterMeta(row.id)?.structured && !getChapterMeta(row.id)?.synthesized"
                      type="info"
                      size="small"
                    >
                      待处理
                    </el-tag>
                  </div>
                </template>
              </el-table-column>

              <el-table-column label="操作" width="200" align="center" fixed="right">
                <template #default="{ row }">
                  <el-button
                    text
                    type="warning"
                    size="small"
                    :loading="row._structuring"
                    @click="handleStructure(row)"
                  >
                    结构化
                  </el-button>
                  <el-button
                    text
                    type="success"
                    size="small"
                    :loading="row._synthesizing"
                    :disabled="!getChapterMeta(row.id)?.structured"
                    @click="handleSynthesize(row)"
                  >
                    合成
                  </el-button>
                  <el-button
                    text
                    type="primary"
                    size="small"
                    :disabled="!getChapterMeta(row.id)?.synthesized"
                    @click="$router.push(`/player/${novel?.id}/${row.id}`)"
                  >
                    播放
                  </el-button>
                </template>
              </el-table-column>

              <template #empty>
                <el-empty v-if="loadError" description="加载失败，请重试" :image-size="80">
                  <el-button type="primary" :loading="loading" @click="loadData">重试</el-button>
                </el-empty>
                <el-empty v-else description="暂无章节，可调整匹配规则后重新解析" :image-size="80">
                  <el-button type="primary" :loading="refreshing" @click="refreshChapters">
                    重新解析章节
                  </el-button>
                </el-empty>
              </template>
            </el-table>
          </el-card>
        </el-col>
      </el-row>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage, ElMessageBox, ElTable } from 'element-plus'
import request, { isHandledError } from '@/api/request'
import Header from '@/components/Header.vue'
import {
  getNovelDetail,
  getChapterList,
  getChapterRules,
  getBatchChapterStatus,
  startStructure,
  startSynthesis,
} from '@/api/novel'

/** 小说信息接口 */
interface NovelInfo {
  id: string
  title: string
  author: string
  chapter_count: number
  status: string
  create_datetime: string
  narration_voice_id: string
}

/** 章节规则接口 */
interface ChapterRule {
  id: string
  name: string
  description: string
  pattern: string
  example: string
}

/** 章节行数据（后端章节仅返回 id / title） */
interface ChapterRow {
  id: number
  title: string
  /** 结构化进行中 */
  _structuring: boolean
  /** 合成进行中 */
  _synthesizing: boolean
}

/** 章节元数据（结构化/合成状态） */
interface ChapterMeta {
  id: number
  title: string
  structured: boolean
  synthesized: boolean
}

const route = useRoute()
const novelId = route.params.id as string
const tableRef = ref<InstanceType<typeof ElTable>>()

const novel = ref<NovelInfo | null>(null)
const chapters = ref<ChapterRow[]>([])
const loading = ref(false)
const loadError = ref(false)
const refreshing = ref(false)

// 章节规则相关
const chapterRules = ref<ChapterRule[]>([])
const selectedRuleId = ref('default')
const customPattern = ref('')

// 章节状态映射
const chapterMetaMap = ref<Record<number, ChapterMeta>>({})

// 批量选择相关
const selectedChapters = ref<ChapterRow[]>([])
const batchStructuring = ref(false)
const batchSynthesizing = ref(false)

// 自动刷新定时器
let autoRefreshTimer: ReturnType<typeof setInterval> | null = null

/** 状态轮询时间窗口（5 分钟） */
const POLL_WINDOW_MS = 5 * 60 * 1000

/** 轮询截止时间戳 */
let pollUntil = 0

/** 延迟刷新定时器集合（卸载时统一清理） */
const pendingTimers = new Set<number>()

/** 是否全选 */
const isAllSelected = computed(() => {
  return chapters.value.length > 0 && selectedChapters.value.length === chapters.value.length
})

/** 是否半选 */
const isIndeterminate = computed(() => {
  return selectedChapters.value.length > 0 && selectedChapters.value.length < chapters.value.length
})

/** 已结构化章节数 */
const structuredCount = computed(() => {
  return Object.values(chapterMetaMap.value).filter(meta => meta.structured).length
})

/** 已合成章节数 */
const synthesizedCount = computed(() => {
  return Object.values(chapterMetaMap.value).filter(meta => meta.synthesized).length
})

/** 待处理章节数 */
const pendingCount = computed(() => {
  return Math.max(0, chapters.value.length - synthesizedCount.value)
})

/** 获取章节元数据 */
function getChapterMeta(chapterId: number): ChapterMeta | undefined {
  return chapterMetaMap.value[chapterId]
}

/** 获取小说状态类型 */
function getStatusType(status: string | undefined) {
  const map: Record<string, string> = {
    uploaded: 'info',
    analyzing: 'warning',
    analyzed: 'success',
    synthesizing: 'warning',
    completed: 'success',
  }
  return ((map[status || ''] || 'info') as 'info' | 'warning' | 'success')
}

/** 获取小说状态文本 */
function getStatusText(status: string | undefined) {
  const map: Record<string, string> = {
    uploaded: '已上传',
    analyzing: '分析中',
    analyzed: '已分析',
    synthesizing: '合成中',
    completed: '已完成',
  }
  return map[status || ''] || status || '未知'
}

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
    create_datetime: typeof raw.create_datetime === 'string' ? raw.create_datetime : '',
    narration_voice_id: typeof raw.narration_voice_id === 'string' ? raw.narration_voice_id : '',
  }
}

/** 解析章节列表（后端章节对象仅包含 id / title） */
function parseChapters(res: unknown): ChapterRow[] {
  const payload = payloadOf(res)
  const list = Array.isArray(payload)
    ? payload
    : payload &&
        typeof payload === 'object' &&
        Array.isArray((payload as { chapters?: unknown }).chapters)
      ? (payload as { chapters: unknown[] }).chapters
      : []

  return list
    .map((item) => {
      const raw = (item ?? {}) as Record<string, unknown>
      const id = typeof raw.id === 'number' ? raw.id : Number(raw.id)
      if (!Number.isFinite(id)) return null
      return {
        id,
        title: typeof raw.title === 'string' && raw.title ? raw.title : `第 ${id} 章`,
        _structuring: false,
        _synthesizing: false,
      }
    })
    .filter((row): row is ChapterRow => row !== null)
}

/** 解析章节匹配规则 */
function parseChapterRules(res: unknown): ChapterRule[] {
  const payload = payloadOf(res)
  const list = Array.isArray(payload)
    ? payload
    : payload &&
        typeof payload === 'object' &&
        Array.isArray((payload as { rules?: unknown }).rules)
      ? (payload as { rules: unknown[] }).rules
      : []

  return list
    .map((item) => {
      const raw = (item ?? {}) as Record<string, unknown>
      if (typeof raw.id !== 'string' || typeof raw.name !== 'string') return null
      return {
        id: raw.id,
        name: raw.name,
        description: typeof raw.description === 'string' ? raw.description : '',
        pattern: typeof raw.pattern === 'string' ? raw.pattern : '',
        example: typeof raw.example === 'string' ? raw.example : '',
      }
    })
    .filter((rule): rule is ChapterRule => rule !== null)
}

/** 解析章节状态列表 */
function parseChapterStatus(res: unknown): ChapterMeta[] {
  const payload = payloadOf(res)
  const list = Array.isArray(payload)
    ? payload
    : payload &&
        typeof payload === 'object' &&
        Array.isArray((payload as { chapters?: unknown }).chapters)
      ? (payload as { chapters: unknown[] }).chapters
      : []

  return list
    .map((item) => {
      const raw = (item ?? {}) as Record<string, unknown>
      const id = typeof raw.id === 'number' ? raw.id : Number(raw.id)
      if (!Number.isFinite(id)) return null
      return {
        id,
        title: typeof raw.title === 'string' ? raw.title : `第 ${id} 章`,
        structured: raw.structured === true,
        synthesized: raw.synthesized === true,
      }
    })
    .filter((meta): meta is ChapterMeta => meta !== null)
}

/** 加载章节规则 */
async function loadChapterRules() {
  try {
    const res = await getChapterRules()
    chapterRules.value = parseChapterRules(res)
  } catch {
    chapterRules.value = []
  }
}

/** 加载章节批量状态 */
async function loadChapterStatus() {
  try {
    const res = await getBatchChapterStatus(novelId)
    const statusList = parseChapterStatus(res)
    const newMap: Record<number, ChapterMeta> = {}
    for (const item of statusList) {
      newMap[item.id] = item
    }
    chapterMetaMap.value = newMap
  } catch {
    // 状态刷新失败不打断主流程，错误已由拦截器提示
  }
}

/** 加载全部数据 */
async function loadData() {
  loading.value = true
  loadError.value = false
  try {
    const [novelRes, chaptersRes] = await Promise.all([
      getNovelDetail(novelId),
      getChapterList(novelId),
    ])

    const parsedNovel = parseNovel(novelRes)
    if (!parsedNovel) {
      throw new Error('小说信息格式异常')
    }
    novel.value = parsedNovel
    chapters.value = parseChapters(chaptersRes)

    // 并行加载规则和状态
    await Promise.all([
      loadChapterRules(),
      loadChapterStatus(),
    ])
  } catch (error) {
    loadError.value = true
    // 拦截器已提示过的错误不再重复弹窗
    if (!isHandledError(error)) {
      ElMessage.error('加载小说详情失败，请重试')
    }
  } finally {
    loading.value = false
  }
}

/** 规则切换（切换后按新规则重新解析章节） */
function handleRuleChange(ruleId: string) {
  if (ruleId !== 'custom') {
    customPattern.value = ''
  }
  void refreshChapters()
}

/** 刷新章节（携带所选匹配规则，强制后端重新解析） */
async function refreshChapters() {
  if (refreshing.value) return
  refreshing.value = true
  try {
    const params: Record<string, string | boolean> = {
      rule_id: selectedRuleId.value,
    }
    if (selectedRuleId.value === 'custom' && customPattern.value.trim()) {
      params.custom_pattern = customPattern.value.trim()
    }
    params.force_refresh = true

    const res = await request.get<unknown>(`/novels/${novelId}/chapters`, { params })
    chapters.value = parseChapters(res)
    await loadChapterStatus()
    ElMessage.success('章节列表已刷新')
  } catch (error) {
    // 拦截器已提示过的错误不再重复弹窗
    if (!isHandledError(error)) {
      ElMessage.error('刷新章节失败，请重试')
    }
  } finally {
    refreshing.value = false
  }
}

/** 表格选择变化 */
function handleSelectionChange(selection: ChapterRow[]) {
  selectedChapters.value = selection
}

/** 全选/取消全选 */
function handleSelectAll(checked: boolean) {
  if (tableRef.value) {
    if (checked) {
      tableRef.value.clearSelection()
      chapters.value.forEach(row => {
        tableRef.value!.toggleRowSelection(row, true)
      })
    } else {
      tableRef.value.clearSelection()
    }
  }
}

/** 反选 */
function handleInverseSelect() {
  if (tableRef.value) {
    const selectedSet = new Set(selectedChapters.value)
    chapters.value.forEach(row => {
      tableRef.value!.toggleRowSelection(row, !selectedSet.has(row))
    })
  }
}

/** 单章结构化 */
async function handleStructure(row: ChapterRow) {
  row._structuring = true
  try {
    await startStructure(novelId, row.id)
    ElMessage.success(`第 ${row.id} 章结构化已启动`)
    startStatusPolling()
    scheduleStatusRefresh(2000)
  } catch (error) {
    // 拦截器已提示过的错误不再重复弹窗
    if (!isHandledError(error)) {
      ElMessage.error(`第 ${row.id} 章结构化启动失败`)
    }
  } finally {
    row._structuring = false
  }
}

/** 单章合成 */
async function handleSynthesize(row: ChapterRow) {
  row._synthesizing = true
  try {
    await startSynthesis(novelId, row.id)
    ElMessage.success(`第 ${row.id} 章合成已启动`)
    startStatusPolling()
    scheduleStatusRefresh(2000)
  } catch (error) {
    // 拦截器已提示过的错误不再重复弹窗
    if (!isHandledError(error)) {
      ElMessage.error(`第 ${row.id} 章合成启动失败`)
    }
  } finally {
    row._synthesizing = false
  }
}

/** 批量结构化 */
async function handleBatchStructure() {
  const count = selectedChapters.value.length
  try {
    await ElMessageBox.confirm(
      `确定要对选中的 ${count} 个章节进行结构化吗？`,
      '批量结构化',
      { confirmButtonText: '确定', cancelButtonText: '取消', type: 'warning' },
    )
  } catch {
    return // 用户取消
  }

  batchStructuring.value = true
  let successCount = 0
  let failCount = 0

  for (const chapter of selectedChapters.value) {
    try {
      await startStructure(novelId, chapter.id)
      successCount++
    } catch {
      failCount++
    }
  }

  batchStructuring.value = false

  if (failCount === 0) {
    ElMessage.success(`已启动 ${successCount} 个章节的结构化`)
  } else {
    ElMessage.warning(`启动完成：成功 ${successCount}，失败 ${failCount}`)
  }

  // 延迟刷新状态
  startStatusPolling()
  scheduleStatusRefresh(3000)
}

/** 批量合成 */
async function handleBatchSynthesis() {
  // 检查选中章节是否都已结构化
  const notStructured = selectedChapters.value.filter(
    ch => !getChapterMeta(ch.id as number)?.structured
  )
  if (notStructured.length > 0) {
    ElMessage.warning(`有 ${notStructured.length} 个章节尚未结构化，请先完成结构化`)
    return
  }

  const count = selectedChapters.value.length
  try {
    await ElMessageBox.confirm(
      `确定要对选中的 ${count} 个章节进行语音合成吗？`,
      '批量合成',
      { confirmButtonText: '确定', cancelButtonText: '取消', type: 'warning' },
    )
  } catch {
    return // 用户取消
  }

  batchSynthesizing.value = true
  let successCount = 0
  let failCount = 0

  for (const chapter of selectedChapters.value) {
    try {
      await startSynthesis(novelId, chapter.id)
      successCount++
    } catch {
      failCount++
    }
  }

  batchSynthesizing.value = false

  if (failCount === 0) {
    ElMessage.success(`已启动 ${successCount} 个章节的语音合成`)
  } else {
    ElMessage.warning(`启动完成：成功 ${successCount}，失败 ${failCount}`)
  }

  // 延迟刷新状态
  startStatusPolling()
  scheduleStatusRefresh(3000)
}

/** 延迟刷新章节状态（组件卸载时清理） */
function scheduleStatusRefresh(delay: number) {
  const timer = window.setTimeout(() => {
    pendingTimers.delete(timer)
    void loadChapterStatus()
  }, delay)
  pendingTimers.add(timer)
}

/**
 * 开始轮询章节状态
 * 仅在启动结构化/合成任务后的时间窗口内轮询，避免无意义请求
 */
function startStatusPolling() {
  pollUntil = Date.now() + POLL_WINDOW_MS
  if (autoRefreshTimer) return

  autoRefreshTimer = setInterval(() => {
    if (Date.now() > pollUntil) {
      stopStatusPolling()
      return
    }
    void loadChapterStatus()
  }, 10000)
}

/** 停止轮询章节状态 */
function stopStatusPolling() {
  if (autoRefreshTimer) {
    clearInterval(autoRefreshTimer)
    autoRefreshTimer = null
  }
}

onMounted(() => {
  void loadData()
})

onUnmounted(() => {
  stopStatusPolling()
  pendingTimers.forEach((timer) => window.clearTimeout(timer))
  pendingTimers.clear()
})
</script>

<style lang="scss" scoped>
.novel-detail-page {
  min-height: 100vh;
  background: var(--bg-color, #f5f7fa);
  transition: background-color 0.3s;
}

.novel-detail-content {
  max-width: 1400px;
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

.rule-hint {
  font-size: 12px;
  color: var(--text-secondary, #909399);
  line-height: 1.5;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.novel-info {
  text-align: center;

  .cover {
    width: 120px;
    height: 160px;
    margin: 0 auto 16px;
    background: var(--bg-color, #f5f7fa);
    border-radius: 8px;
    display: flex;
    align-items: center;
    justify-content: center;
  }

  h2 {
    margin: 0 0 8px;
    font-size: 20px;
    color: var(--text-primary, #333);
  }

  .author {
    color: var(--text-secondary, #999);
    margin-bottom: 16px;
  }

  .actions {
    margin-top: 16px;
    display: flex;
    gap: 12px;
    justify-content: center;
  }
}

.rule-selector {
  display: flex;
  align-items: center;
  margin-bottom: 16px;
  flex-wrap: wrap;
  gap: 8px;
}

.rule-option {
  display: flex;
  flex-direction: column;

  .rule-desc {
    font-size: 12px;
    color: var(--text-secondary, #999);
  }
}

.batch-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
  padding: 8px 12px;
  background: var(--bg-color, #f5f7fa);
  border-radius: 6px;

  .batch-left {
    display: flex;
    align-items: center;
    gap: 12px;
  }

  .batch-right {
    display: flex;
    gap: 8px;
  }

  .selected-count {
    font-size: 13px;
    color: var(--text-secondary, #666);

    strong {
      color: var(--el-color-primary);
    }
  }
}

.status-tags {
  display: flex;
  gap: 4px;
  justify-content: center;
  flex-wrap: wrap;
}
</style>
