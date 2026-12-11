<template>
  <div class="page-container">
    <div class="page-header">
      <span class="page-title">系统信息</span>
      <div>
        <el-switch
          v-model="autoRefresh"
          active-text="自动刷新"
          inactive-text=""
          style="margin-right: 16px"
        />
        <el-button type="primary" @click="loadAllData">
          <el-icon><Refresh /></el-icon>刷新
        </el-button>
      </div>
    </div>

    <el-row :gutter="16">
      <!-- CPU 使用率 -->
      <el-col :span="12">
        <el-card shadow="hover">
          <template #header><span>CPU 使用率</span></template>
          <div ref="cpuChartRef" style="height: 280px" />
        </el-card>
      </el-col>

      <!-- 内存使用率 -->
      <el-col :span="12">
        <el-card shadow="hover">
          <template #header><span>内存使用率</span></template>
          <div ref="memoryChartRef" style="height: 280px" />
        </el-card>
      </el-col>
    </el-row>

    <el-row :gutter="16" style="margin-top: 16px">
      <!-- 磁盘使用情况 -->
      <el-col :span="12">
        <el-card shadow="hover">
          <template #header><span>磁盘使用情况</span></template>
          <div ref="diskChartRef" style="height: 280px" />
        </el-card>
      </el-col>

      <!-- 系统信息详情 -->
      <el-col :span="12">
        <el-card shadow="hover">
          <template #header><span>系统详情</span></template>
          <el-descriptions :column="1" border>
            <el-descriptions-item label="操作系统">{{ systemInfo.platform?.system || '-' }} {{ systemInfo.platform?.release || '' }}</el-descriptions-item>
            <el-descriptions-item label="Python 版本">{{ systemInfo.platform?.python_version || '-' }}</el-descriptions-item>
            <el-descriptions-item label="CPU 核心数">{{ systemInfo.cpu?.count || '-' }}</el-descriptions-item>
            <el-descriptions-item label="总内存">{{ formatGB(systemInfo.memory?.total) }}</el-descriptions-item>
            <el-descriptions-item label="可用内存">{{ formatGB(systemInfo.memory?.available) }}</el-descriptions-item>
            <el-descriptions-item label="内存使用率">{{ systemInfo.memory?.percent || 0 }}%</el-descriptions-item>
            <el-descriptions-item label="磁盘总容量">{{ formatGB(systemInfo.disk?.total) }}</el-descriptions-item>
            <el-descriptions-item label="磁盘已用">{{ formatGB(systemInfo.disk?.used) }}</el-descriptions-item>
            <el-descriptions-item label="磁盘可用">{{ formatGB(systemInfo.disk?.free) }}</el-descriptions-item>
            <el-descriptions-item label="磁盘使用率">{{ systemInfo.disk?.percent || 0 }}%</el-descriptions-item>
          </el-descriptions>
        </el-card>
      </el-col>
    </el-row>

    <!-- GPU 信息 -->
    <el-row :gutter="16" style="margin-top: 16px">
      <el-col :span="24">
        <el-card shadow="hover">
          <template #header>
            <div style="display: flex; justify-content: space-between; align-items: center">
              <span>GPU 信息</span>
              <el-tag v-if="systemInfo.gpu?.available" type="success" size="small">CUDA {{ systemInfo.gpu?.cuda_version || '-' }}</el-tag>
              <el-tag v-else type="info" size="small">不可用</el-tag>
            </div>
          </template>

          <div v-if="systemInfo.gpu?.available && systemInfo.gpu?.gpus?.length">
            <el-row :gutter="16">
              <el-col v-for="gpu in systemInfo.gpu.gpus" :key="gpu.index" :span="24">
                <el-descriptions :column="2" border style="margin-bottom: 16px">
                  <el-descriptions-item label="GPU 名称" :span="2">{{ gpu.name }}</el-descriptions-item>
                  <el-descriptions-item label="显存使用率">
                    <el-progress
                      :percentage="gpu.memory?.percent || 0"
                      :color="gpu.memory?.percent > 80 ? '#f56c6c' : gpu.memory?.percent > 60 ? '#e6a23c' : '#67c23a'"
                      :stroke-width="20"
                      :text-inside="true"
                    />
                  </el-descriptions-item>
                  <el-descriptions-item label="算力利用率">
                    <el-progress
                      v-if="gpu.utilization !== null && gpu.utilization !== undefined"
                      :percentage="gpu.utilization"
                      :color="gpu.utilization > 80 ? '#f56c6c' : gpu.utilization > 60 ? '#e6a23c' : '#409eff'"
                      :stroke-width="20"
                      :text-inside="true"
                    />
                    <span v-else style="color: var(--text-secondary)">需要安装 pynvml</span>
                  </el-descriptions-item>
                  <el-descriptions-item label="已用显存">{{ formatGB(gpu.memory?.used) }}</el-descriptions-item>
                  <el-descriptions-item label="总显存">{{ formatGB(gpu.memory?.total) }}</el-descriptions-item>
                  <el-descriptions-item label="可用显存">{{ formatGB(gpu.memory?.free) }}</el-descriptions-item>
                  <el-descriptions-item label="GPU 索引">{{ gpu.index }}</el-descriptions-item>
                </el-descriptions>
              </el-col>
            </el-row>
          </div>

          <el-empty v-else description="未检测到 GPU 或 CUDA 不可用" />
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted, onActivated, onDeactivated, watch, nextTick } from 'vue'
import { echarts, type ECOption, type ECharts } from '@/utils/echarts'
import { getSystemInfo } from '@/api/monitor'
import { cssVar, watchThemeChange } from '@/utils/theme'

defineOptions({ name: 'MonitorSystem' })

const systemInfo = ref<Record<string, any>>({})
const autoRefresh = ref(true)

const cpuChartRef = ref<HTMLElement>()
const memoryChartRef = ref<HTMLElement>()
const diskChartRef = ref<HTMLElement>()
let cpuChart: ECharts | null = null
let memoryChart: ECharts | null = null
let diskChart: ECharts | null = null
let refreshTimer: ReturnType<typeof setInterval> | null = null
/** 在途轮询请求的取消器：离开页面/隐藏时中止，避免浏览器报 ERR_ABORTED */
let pollAbort: AbortController | null = null

/** resize 监听是否已绑定 */
let resizeBound = false
/** visibilitychange 监听是否已绑定 */
let visibilityBound = false
/** 主题监听取消函数 */
let stopThemeWatch: (() => void) | null = null

/** 格式化 GB 单位（后端返回的已经是 GB） */
function formatGB(gb: number | undefined): string {
  if (gb === undefined || gb === null) return '-'
  return gb.toFixed(2) + ' GB'
}

/** 创建仪表盘配置（颜色取自 CSS 变量，跟随暗色模式） */
function createGaugeOption(title: string, value: number, color: string): ECOption {
  return {
    series: [{
      type: 'gauge',
      startAngle: 200,
      endAngle: -20,
      min: 0,
      max: 100,
      progress: { show: true, width: 18, itemStyle: { color } },
      axisLine: { lineStyle: { width: 18, color: [[1, cssVar('--border-color-light', '#e6e6e6')]] } },
      axisTick: { show: false },
      splitLine: { length: 10, lineStyle: { width: 2, color: cssVar('--text-secondary', '#999') } },
      pointer: { show: false },
      axisLabel: { color: 'inherit', distance: 25, fontSize: 12 },
      detail: {
        valueAnimation: true,
        formatter: '{value}%',
        color: 'inherit',
        fontSize: 28,
        offsetCenter: [0, '10%']
      },
      title: { show: true, offsetCenter: [0, '40%'], fontSize: 14, color: cssVar('--text-secondary', '#999') },
      data: [{ value, name: title }]
    }]
  }
}

/** 初始化 CPU 图表 */
function initCpuChart() {
  if (!cpuChartRef.value) return
  if (!cpuChart) cpuChart = echarts.init(cpuChartRef.value)
  cpuChart.setOption(createGaugeOption('CPU', 0, cssVar('--primary-color', '#409eff')))
}

/** 初始化内存图表 */
function initMemoryChart() {
  if (!memoryChartRef.value) return
  if (!memoryChart) memoryChart = echarts.init(memoryChartRef.value)
  memoryChart.setOption(createGaugeOption('内存', 0, cssVar('--success-color', '#67c23a')))
}

/** 初始化磁盘图表 */
function initDiskChart() {
  if (!diskChartRef.value) return
  if (!diskChart) diskChart = echarts.init(diskChartRef.value)
  diskChart.setOption(createGaugeOption('磁盘', 0, cssVar('--warning-color', '#e6a23c')))
}

/** 中止在途的轮询请求（取消不会弹全局提示，拦截器已识别 ERR_CANCELED） */
function abortInFlight() {
  if (pollAbort) {
    pollAbort.abort()
    pollAbort = null
  }
}

/** 加载系统数据 */
async function loadAllData() {
  // 上一次请求还没回来就再发一次时，先取消旧的，避免响应乱序覆盖
  abortInFlight()
  const controller = new AbortController()
  pollAbort = controller
  try {
    const res = await getSystemInfo({ signal: controller.signal }) as any
    const data = res?.data || res
    systemInfo.value = data || {}

    cpuChart?.setOption({
      series: [{ data: [{ value: data?.cpu?.percent || 0, name: 'CPU' }] }]
    })
    memoryChart?.setOption({
      series: [{ data: [{ value: data?.memory?.percent || 0, name: '内存' }] }]
    })
    diskChart?.setOption({
      series: [{ data: [{ value: data?.disk?.percent || 0, name: '磁盘' }] }]
    })
  } catch {
    // 使用默认值（请求被取消时同样走这里，不提示）
  } finally {
    if (pollAbort === controller) pollAbort = null
  }
}

/** 启动/停止自动刷新 */
function setupAutoRefresh() {
  clearRefreshTimer()
  // 页面不可见时暂停轮询，避免后台标签页持续发请求被浏览器中断（ERR_ABORTED）
  if (autoRefresh.value && isPageVisible()) {
    refreshTimer = setInterval(loadAllData, 5000)
  }
}

/** 清理自动刷新定时器 */
function clearRefreshTimer() {
  if (refreshTimer) {
    clearInterval(refreshTimer)
    refreshTimer = null
  }
}

/** 页面当前是否可见 */
function isPageVisible(): boolean {
  return typeof document === 'undefined' || document.visibilityState !== 'hidden'
}

/**
 * 可见性变化处理
 * 隐藏：暂停轮询；恢复可见：立即补一次请求，并按原周期继续轮询
 */
function handleVisibilityChange() {
  if (!isPageVisible()) {
    clearRefreshTimer()
    abortInFlight()
    return
  }
  // 自动刷新关闭时不自动补请求，保持开关语义
  if (!autoRefresh.value) return
  loadAllData()
  setupAutoRefresh()
}

/** 绑定可见性监听 */
function bindVisibility() {
  if (visibilityBound) return
  document.addEventListener('visibilitychange', handleVisibilityChange)
  visibilityBound = true
}

/** 解绑可见性监听 */
function unbindVisibility() {
  if (!visibilityBound) return
  document.removeEventListener('visibilitychange', handleVisibilityChange)
  visibilityBound = false
}

/** 窗口大小变化 */
function handleResize() {
  cpuChart?.resize()
  memoryChart?.resize()
  diskChart?.resize()
}

/** 绑定 resize 监听 */
function bindResize() {
  if (resizeBound) return
  window.addEventListener('resize', handleResize)
  resizeBound = true
}

/** 解绑 resize 监听 */
function unbindResize() {
  if (!resizeBound) return
  window.removeEventListener('resize', handleResize)
  resizeBound = false
}

/** 暗色/亮色切换后重绘仪表盘 */
function refreshChartTheme() {
  if (!cpuChart) return
  initCpuChart()
  initMemoryChart()
  initDiskChart()
  loadAllData()
}

watch(autoRefresh, setupAutoRefresh)

onMounted(() => {
  nextTick(() => {
    initCpuChart()
    initMemoryChart()
    initDiskChart()
    loadAllData()
    setupAutoRefresh()
    bindResize()
  })
  stopThemeWatch = watchThemeChange(refreshChartTheme)
  bindVisibility()
})

// keep-alive：离开时必须停掉定时器与监听，否则会持续对已卸载 DOM setOption
onActivated(() => {
  bindResize()
  bindVisibility()
  loadAllData()
  setupAutoRefresh()
})

onDeactivated(() => {
  unbindResize()
  unbindVisibility()
  clearRefreshTimer()
  abortInFlight()
})

onUnmounted(() => {
  unbindResize()
  unbindVisibility()
  clearRefreshTimer()
  abortInFlight()
  if (stopThemeWatch) stopThemeWatch()
  cpuChart?.dispose()
  memoryChart?.dispose()
  diskChart?.dispose()
  cpuChart = null
  memoryChart = null
  diskChart = null
})
</script>
