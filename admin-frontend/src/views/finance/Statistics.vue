<template>
  <div class="page-container">
    <!-- 财务概览卡片 -->
    <el-row :gutter="16" style="margin-bottom: 16px">
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card stat-card-primary">
          <div class="stat-icon"><el-icon :size="24"><Money /></el-icon></div>
          <div class="stat-content">
            <span class="stat-value">¥{{ formatMoney(overview.totalIncome) }}</span>
            <span class="stat-label">总收入</span>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card stat-card-success">
          <div class="stat-icon"><el-icon :size="24"><TrendCharts /></el-icon></div>
          <div class="stat-content">
            <span class="stat-value">¥{{ formatMoney(overview.todayIncome) }}</span>
            <span class="stat-label">今日收入</span>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card stat-card-warning">
          <div class="stat-icon"><el-icon :size="24"><Wallet /></el-icon></div>
          <div class="stat-content">
            <span class="stat-value">¥{{ formatMoney(overview.totalRecharge) }}</span>
            <span class="stat-label">总充值</span>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card stat-card-danger">
          <div class="stat-icon"><el-icon :size="24"><CreditCard /></el-icon></div>
          <div class="stat-content">
            <span class="stat-value">¥{{ formatMoney(overview.totalConsumption) }}</span>
            <span class="stat-label">总消费</span>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 收入趋势图 -->
    <el-card shadow="hover">
      <template #header>
        <div class="card-header">
          <span>收入趋势</span>
          <el-radio-group v-model="timeRange" size="small" @change="loadIncomeChart">
            <el-radio-button value="week">近7天</el-radio-button>
            <el-radio-button value="month">近30天</el-radio-button>
            <el-radio-button value="year">近1年</el-radio-button>
          </el-radio-group>
        </div>
      </template>
      <div ref="incomeChartRef" style="height: 400px" />
    </el-card>

    <!-- 充值/消费对比图 -->
    <el-row :gutter="16" style="margin-top: 16px">
      <el-col :span="12">
        <el-card shadow="hover">
          <template #header><span>充值方式占比</span></template>
          <div ref="rechargePieRef" style="height: 300px" />
        </el-card>
      </el-col>
      <el-col :span="12">
        <el-card shadow="hover">
          <template #header><span>消费类型占比</span></template>
          <div ref="consumptionPieRef" style="height: 300px" />
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted, onActivated, onDeactivated, nextTick } from 'vue'
import { echarts, type ECharts } from '@/utils/echarts'
import { getFinanceStatistics } from '@/api/finance'
import { cssVar, watchThemeChange } from '@/utils/theme'

defineOptions({ name: 'FinanceStatistics' })

const overview = ref<Record<string, any>>({})
const timeRange = ref('week')

const incomeChartRef = ref<HTMLElement>()
const rechargePieRef = ref<HTMLElement>()
const consumptionPieRef = ref<HTMLElement>()
let incomeChart: ECharts | null = null
let rechargePie: ECharts | null = null
let consumptionPie: ECharts | null = null

/** resize 监听是否已绑定 */
let resizeBound = false
/** 主题监听取消函数 */
let stopThemeWatch: (() => void) | null = null

/** 格式化金额（后端单位为元） */
function formatMoney(amount: number | undefined): string {
  return Number(amount || 0).toFixed(2)
}

/** 图表主题色（读取 CSS 变量，跟随暗色模式） */
function themeColors() {
  return {
    success: cssVar('--success-color', '#67c23a'),
    primary: cssVar('--primary-color', '#409eff'),
    surface: cssVar('--card-bg', '#ffffff')
  }
}

/** 初始化收入趋势图 */
function initIncomeChart() {
  if (!incomeChartRef.value) return
  if (!incomeChart) incomeChart = echarts.init(incomeChartRef.value)
  const colors = themeColors()
  incomeChart.setOption({
    tooltip: { trigger: 'axis' },
    legend: { data: ['充值收入', '消费支出'] },
    grid: { left: '3%', right: '4%', bottom: '3%', containLabel: true },
    xAxis: { type: 'category', boundaryGap: false, data: [] },
    yAxis: { type: 'value', axisLabel: { formatter: '¥{value}' } },
    series: [
      { name: '充值收入', type: 'line', smooth: true, areaStyle: { opacity: 0.3 }, itemStyle: { color: colors.success }, data: [] },
      { name: '消费支出', type: 'line', smooth: true, areaStyle: { opacity: 0.3 }, itemStyle: { color: colors.primary }, data: [] }
    ]
  })
}

/** 初始化充值方式饼图 */
function initRechargePie() {
  if (!rechargePieRef.value) return
  if (!rechargePie) rechargePie = echarts.init(rechargePieRef.value)
  const colors = themeColors()
  rechargePie.setOption({
    tooltip: { trigger: 'item' },
    legend: { orient: 'vertical', left: 'left' },
    series: [{
      type: 'pie',
      radius: ['40%', '70%'],
      avoidLabelOverlap: false,
      itemStyle: { borderRadius: 10, borderColor: colors.surface, borderWidth: 2 },
      label: { show: false, position: 'center' },
      emphasis: { label: { show: true, fontSize: 16, fontWeight: 'bold' } },
      labelLine: { show: false },
      data: [
        { value: 0, name: '微信支付' },
        { value: 0, name: '支付宝' },
        { value: 0, name: '管理员充值' }
      ]
    }]
  })
}

/** 初始化消费类型饼图 */
function initConsumptionPie() {
  if (!consumptionPieRef.value) return
  if (!consumptionPie) consumptionPie = echarts.init(consumptionPieRef.value)
  const colors = themeColors()
  consumptionPie.setOption({
    tooltip: { trigger: 'item' },
    legend: { orient: 'vertical', left: 'left' },
    series: [{
      type: 'pie',
      radius: ['40%', '70%'],
      avoidLabelOverlap: false,
      itemStyle: { borderRadius: 10, borderColor: colors.surface, borderWidth: 2 },
      label: { show: false, position: 'center' },
      emphasis: { label: { show: true, fontSize: 16, fontWeight: 'bold' } },
      labelLine: { show: false },
      data: [
        { value: 0, name: '语音合成' },
        { value: 0, name: '音色生成' },
        { value: 0, name: '其他' }
      ]
    }]
  })
}

/** 加载概览数据 */
async function loadOverview() {
  try {
    const res = await getFinanceStatistics() as any
    const data = res?.data || res
    overview.value = data || {}

    // 更新饼图数据（如果后端返回了这些数据）
    if (data?.rechargeByMethod && rechargePie) {
      rechargePie.setOption({
        series: [{
          data: [
            { value: data.rechargeByMethod.wechat || 0, name: '微信支付' },
            { value: data.rechargeByMethod.alipay || 0, name: '支付宝' },
            { value: data.rechargeByMethod.admin || 0, name: '管理员充值' }
          ]
        }]
      })
    }

    if (data?.consumptionByType && consumptionPie) {
      consumptionPie.setOption({
        series: [{
          data: [
            { value: data.consumptionByType.tts || 0, name: '语音合成' },
            { value: data.consumptionByType.voice || 0, name: '音色生成' },
            { value: data.consumptionByType.other || 0, name: '其他' }
          ]
        }]
      })
    }
  } catch {
    // 财务统计接口可能未实现，使用默认值
    console.warn('财务统计接口不可用，请确认后端已实现 /api/orders/statistics/ 接口')
  }
}

/**
 * 渲染收入趋势
 *
 * 后端当前返回 {dates, values}（单条序列）；
 * 若后端补齐为 {dates, recharge, consumption} 则自动切换为双序列。
 */
function renderTrend(trend: any) {
  if (!incomeChart) return
  const dates = trend?.dates || []
  const hasSplit = Array.isArray(trend?.recharge)
  const recharge = hasSplit ? trend.recharge : (trend?.values || [])
  const consumption = hasSplit ? (trend.consumption || []) : []
  const colors = themeColors()

  const series = hasSplit
    ? [
        { name: '充值收入', type: 'line', smooth: true, areaStyle: { opacity: 0.3 }, itemStyle: { color: colors.success }, data: recharge },
        { name: '消费支出', type: 'line', smooth: true, areaStyle: { opacity: 0.3 }, itemStyle: { color: colors.primary }, data: consumption }
      ]
    : [
        { name: '收入', type: 'line', smooth: true, areaStyle: { opacity: 0.3 }, itemStyle: { color: colors.primary }, data: recharge }
      ]

  incomeChart.setOption(
    {
      legend: { data: series.map((s) => s.name) },
      xAxis: { data: dates },
      series
    },
    { replaceMerge: ['series', 'legend'] }
  )
}

/** 加载收入趋势 */
async function loadIncomeChart() {
  try {
    const res = await getFinanceStatistics({ start_date: timeRange.value }) as any
    const data = res?.data || res
    if (data?.trend) {
      renderTrend(data.trend)
    }
  } catch {
    // 使用默认值
  }
}

/** 窗口大小变化 */
function handleResize() {
  incomeChart?.resize()
  rechargePie?.resize()
  consumptionPie?.resize()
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
  if (!incomeChart) return
  initIncomeChart()
  initRechargePie()
  initConsumptionPie()
  await loadOverview()
  await loadIncomeChart()
}

onMounted(() => {
  nextTick(() => {
    initIncomeChart()
    initRechargePie()
    initConsumptionPie()
    loadOverview()
    loadIncomeChart()
    bindResize()
  })
  stopThemeWatch = watchThemeChange(refreshChartTheme)
})

// keep-alive：离开时解绑监听与定时器，回来时重新拉数据
onActivated(() => {
  bindResize()
  loadOverview()
  loadIncomeChart()
})

onDeactivated(() => {
  unbindResize()
})

onUnmounted(() => {
  unbindResize()
  if (stopThemeWatch) stopThemeWatch()
  incomeChart?.dispose()
  rechargePie?.dispose()
  consumptionPie?.dispose()
  incomeChart = null
  rechargePie = null
  consumptionPie = null
})
</script>

<style lang="scss" scoped>
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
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
</style>
