<template>
  <div class="dashboard-page">
    <!-- 统计卡片 -->
    <el-row :gutter="16" class="stat-cards">
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card stat-card-primary">
          <div class="stat-icon">
            <el-icon :size="24"><User /></el-icon>
          </div>
          <div class="stat-content">
            <span class="stat-value">{{ stats.totalUsers || 0 }}</span>
            <span class="stat-label">总用户数</span>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card stat-card-success">
          <div class="stat-icon">
            <el-icon :size="24"><ShoppingCart /></el-icon>
          </div>
          <div class="stat-content">
            <span class="stat-value">{{ stats.totalOrders || 0 }}</span>
            <span class="stat-label">总订单数</span>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card stat-card-warning">
          <div class="stat-icon">
            <el-icon :size="24"><Money /></el-icon>
          </div>
          <div class="stat-content">
            <span class="stat-value">¥{{ formatMoney(stats.totalIncome) }}</span>
            <span class="stat-label">总收入</span>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card stat-card-danger">
          <div class="stat-icon">
            <el-icon :size="24"><TrendCharts /></el-icon>
          </div>
          <div class="stat-content">
            <span class="stat-value">{{ stats.activeUsers || 0 }}</span>
            <span class="stat-label">今日活跃用户</span>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <el-row :gutter="16" style="margin-top: 16px">
      <!-- 收入趋势图 -->
      <el-col :span="16">
        <el-card shadow="hover">
          <template #header>
            <div class="card-header">
              <span>收入趋势</span>
              <el-radio-group v-model="chartRange" size="small" @change="loadTrendData">
                <el-radio-button value="week">近7天</el-radio-button>
                <el-radio-button value="month">近30天</el-radio-button>
              </el-radio-group>
            </div>
          </template>
          <div ref="trendChartRef" style="height: 350px" />
        </el-card>
      </el-col>

      <!-- 系统状态 -->
      <el-col :span="8">
        <el-card shadow="hover">
          <template #header>
            <span>系统状态</span>
          </template>
          <div class="system-status">
            <div class="status-item">
              <span class="status-label">FastAPI 服务</span>
              <el-tag type="success" size="small">运行中</el-tag>
            </div>
            <div class="status-item">
              <span class="status-label">VoxCPM2 模型</span>
              <el-tag :type="systemStatus.voxcpmLoaded ? 'success' : 'danger'" size="small">
                {{ systemStatus.voxcpmLoaded ? '已加载' : '未加载' }}
              </el-tag>
            </div>
            <div class="status-item">
              <span class="status-label">CPU 使用率</span>
              <el-progress :percentage="systemStatus.cpuUsage || 0" :stroke-width="10" style="width: 120px" />
            </div>
            <div class="status-item">
              <span class="status-label">内存使用率</span>
              <el-progress :percentage="systemStatus.memoryUsage || 0" :stroke-width="10" style="width: 120px" />
            </div>
            <div class="status-item">
              <span class="status-label">GPU 显存</span>
              <el-progress :percentage="systemStatus.gpuUsage || 0" :stroke-width="10" style="width: 120px" />
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 最新订单 -->
    <el-card shadow="hover" style="margin-top: 16px">
      <template #header>
        <div class="card-header">
          <span>最新订单</span>
          <el-button text type="primary" @click="$router.push('/business/order')">查看更多</el-button>
        </div>
      </template>
      <el-table :data="recentOrders" style="width: 100%">
        <el-table-column prop="order_no" label="订单号" width="200" />
        <el-table-column prop="username" label="用户" width="120" />
        <el-table-column prop="order_type" label="类型" width="120" align="center">
          <template #default="{ row }">
            <el-tag :type="getOrderTypeTag(row.order_type)" size="small">
              {{ getOrderTypeText(row.order_type) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="amount" label="金额" width="120" align="right">
          <template #default="{ row }">
            <span style="color: var(--danger-color)">
              ¥{{ formatMoney(row.amount) }}
            </span>
          </template>
        </el-table-column>
        <el-table-column prop="status" label="状态" width="100" align="center">
          <template #default="{ row }">
            <el-tag :type="getStatusType(row.status)" size="small">
              {{ getStatusText(row.status) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="create_datetime" label="创建时间" min-width="180" />
        <template #empty>
          <el-empty description="暂无订单数据" :image-size="80" />
        </template>
      </el-table>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted, onActivated, onDeactivated, nextTick } from 'vue'
import { echarts, type ECharts } from '@/utils/echarts'
import { getFinanceStatistics } from '@/api/finance'
import { getOrders } from '@/api/business'
import { getSystemInfo } from '@/api/monitor'
import { cssVar, watchThemeChange } from '@/utils/theme'

defineOptions({ name: 'Dashboard' })

const trendChartRef = ref<HTMLElement>()
const chartRange = ref('week')
const stats = ref<Record<string, any>>({})
const recentOrders = ref<any[]>([])
const systemStatus = ref<Record<string, any>>({})
let trendChart: ECharts | null = null

/** resize 监听是否已绑定 */
let resizeBound = false
/** 主题监听取消函数 */
let stopThemeWatch: (() => void) | null = null

/** 格式化金额（后端单位为元） */
function formatMoney(amount: number | undefined): string {
  return Number(amount || 0).toFixed(2)
}

/** 订单类型标签颜色 */
function getOrderTypeTag(orderType: string) {
  const map: Record<string, string> = { tts_synthesis: 'success', voice_clone: 'warning', subscription: '' }
  return (map[orderType] || 'info') as any
}

/** 订单类型文本 */
function getOrderTypeText(orderType: string) {
  const map: Record<string, string> = { tts_synthesis: 'TTS 合成', voice_clone: '声音克隆', subscription: '订阅服务' }
  return map[orderType] || orderType || '-'
}

/** 订单状态样式 */
function getStatusType(status: number) {
  const map: Record<number, string> = { 0: 'info', 1: 'success', 2: 'info', 3: 'warning', 4: 'success' }
  return (map[status] || 'info') as any
}

/** 订单状态文本 */
function getStatusText(status: number) {
  const map: Record<number, string> = { 0: '待支付', 1: '已支付', 2: '已取消', 3: '已退款', 4: '已完成' }
  return map[status] || String(status)
}

/** 初始化收入趋势图 */
function initTrendChart() {
  if (!trendChartRef.value) return
  if (!trendChart) trendChart = echarts.init(trendChartRef.value)
  updateTrendChart(['周一', '周二', '周三', '周四', '周五', '周六', '周日'], [0, 0, 0, 0, 0, 0, 0])
}

/** 更新趋势图数据 */
function updateTrendChart(xData: string[], yData: number[]) {
  if (!trendChart) return
  trendChart.setOption({
    tooltip: { trigger: 'axis' },
    grid: { left: '3%', right: '4%', bottom: '3%', containLabel: true },
    xAxis: { type: 'category', boundaryGap: false, data: xData },
    yAxis: { type: 'value', axisLabel: { formatter: '¥{value}' } },
    series: [
      {
        name: '收入',
        type: 'line',
        smooth: true,
        areaStyle: { opacity: 0.3 },
        itemStyle: { color: cssVar('--primary-color', '#409eff') },
        data: yData
      }
    ]
  })
}

/** 加载趋势数据 */
async function loadTrendData() {
  try {
    const res = await getFinanceStatistics({ start_date: chartRange.value }) as any
    const data = res?.data || res
    if (data?.trend) {
      updateTrendChart(data.trend.dates || [], data.trend.values || [])
    }
  } catch {
    // 使用默认空数据
  }
}

/** 加载概览数据 */
async function loadStats() {
  try {
    const res = await getFinanceStatistics() as any
    stats.value = res?.data || res || {}
  } catch {
    // 使用默认值
  }
}

/** 加载最新订单 */
async function loadRecentOrders() {
  try {
    const res = await getOrders({ page: 1, limit: 5 }) as any
    const data = res?.data || res
    recentOrders.value = data?.items || data?.data || data?.results || (Array.isArray(data) ? data : [])
  } catch {
    // 使用空列表
  }
}

/** 加载系统状态 */
async function loadSystemStatus() {
  try {
    const res = await getSystemInfo() as any
    const data = res?.data || res || {}
    // 映射后端嵌套结构到前端扁平结构
    systemStatus.value = {
      cpuUsage: data.cpu?.percent || 0,
      memoryUsage: data.memory?.percent || 0,
      gpuUsage: 0, // 后端暂不支持 GPU 信息
      voxcpmLoaded: false, // 需要从其他接口获取
      cpuCount: data.cpu?.count || 0,
      memoryTotal: data.memory?.total || 0,
      memoryUsed: data.memory?.used || 0,
      diskTotal: data.disk?.total || 0,
      diskUsed: data.disk?.used || 0,
      diskPercent: data.disk?.percent || 0,
    }
  } catch {
    // 使用默认值
  }
}

/** 窗口大小变化 */
function handleResize() {
  trendChart?.resize()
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

/** 暗色/亮色切换后重绘图表 */
async function refreshChartTheme() {
  if (!trendChart) return
  initTrendChart()
  await loadTrendData()
}

onMounted(() => {
  nextTick(() => {
    initTrendChart()
    loadStats()
    loadRecentOrders()
    loadTrendData()
    loadSystemStatus()
    bindResize()
  })
  stopThemeWatch = watchThemeChange(refreshChartTheme)
})

// keep-alive：离开时解绑监听，回来时重新拉数据
onActivated(() => {
  bindResize()
  loadStats()
  loadRecentOrders()
  loadTrendData()
  loadSystemStatus()
})

onDeactivated(() => {
  unbindResize()
})

onUnmounted(() => {
  unbindResize()
  if (stopThemeWatch) stopThemeWatch()
  trendChart?.dispose()
  trendChart = null
})
</script>

<style lang="scss" scoped>
.stat-cards {
  margin-bottom: 0;
}

.stat-card {
  :deep(.el-card__body) {
    display: flex;
    align-items: center;
    gap: 16px;
    padding: 20px;
  }
}

.stat-icon {
  width: 48px;
  height: 48px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--text-on-primary);
  flex-shrink: 0;
}

.stat-card-primary .stat-icon { background: linear-gradient(135deg, #409eff, #79bbff); }
.stat-card-success .stat-icon { background: linear-gradient(135deg, #67c23a, #95d475); }
.stat-card-warning .stat-icon { background: linear-gradient(135deg, #e6a23c, #eebe77); }
.stat-card-danger  .stat-icon { background: linear-gradient(135deg, #f56c6c, #f89898); }

.stat-content {
  display: flex;
  flex-direction: column;

  .stat-value {
    font-size: 24px;
    font-weight: 700;
    color: var(--text-primary);
    line-height: 1.2;
  }

  .stat-label {
    font-size: 13px;
    color: var(--text-secondary);
    margin-top: 4px;
  }
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.system-status {
  .status-item {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 12px 0;
    border-bottom: 1px solid var(--border-color-light);

    &:last-child {
      border-bottom: none;
    }

    .status-label {
      font-size: 14px;
      color: var(--text-regular);
    }
  }
}
</style>
