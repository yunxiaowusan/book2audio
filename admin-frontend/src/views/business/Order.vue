<template>
  <div class="page-container">
    <!-- 搜索栏 -->
    <div class="search-bar">
      <el-input
        v-model="searchForm.order_no"
        placeholder="订单号"
        prefix-icon="Search"
        clearable
        style="width: 200px"
        @clear="loadOrders"
        @keyup.enter="loadOrders"
      />
      <el-select v-model="searchForm.status" placeholder="状态" clearable style="width: 120px" @change="loadOrders">
        <el-option label="待支付" :value="0" />
        <el-option label="已支付" :value="1" />
        <el-option label="已取消" :value="2" />
        <el-option label="已退款" :value="3" />
        <el-option label="已完成" :value="4" />
      </el-select>
      <el-date-picker
        v-model="dateRange"
        type="daterange"
        range-separator="至"
        start-placeholder="开始日期"
        end-placeholder="结束日期"
        style="width: 260px"
        @change="loadOrders"
      />
      <el-button type="primary" @click="loadOrders">
        <el-icon><Search /></el-icon>查询
      </el-button>
      <el-button @click="resetSearch">
        <el-icon><Refresh /></el-icon>重置
      </el-button>
    </div>

    <!-- 订单表格 -->
    <el-table :data="orders" style="width: 100%" v-loading="loading" border stripe>
      <el-table-column prop="order_no" label="订单号" width="200" />
      <el-table-column prop="username" label="用户" width="120" />
      <el-table-column prop="order_type" label="类型" width="100" align="center">
        <template #default="{ row }">
          <el-tag :type="getOrderTypeTag(row.order_type)" size="small">
            {{ getOrderTypeText(row.order_type) }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="amount" label="金额" width="120" align="right">
        <template #default="{ row }">
          <span style="color: var(--danger-color); font-weight: 600">
            ¥{{ Number(row.amount || 0).toFixed(2) }}
          </span>
        </template>
      </el-table-column>
      <el-table-column prop="status" label="状态" width="100" align="center">
        <template #default="{ row }">
          <el-tag :type="getStatusType(row.status)" size="small">{{ getStatusText(row.status) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="payment_method" label="支付方式" width="100" align="center">
        <template #default="{ row }">
          {{ getPayMethodText(row.payment_method) }}
        </template>
      </el-table-column>
      <el-table-column prop="description" label="说明" min-width="180" show-overflow-tooltip />
      <el-table-column prop="create_datetime" label="创建时间" width="180" />
      <el-table-column label="操作" width="100" align="center" fixed="right">
        <template #default="{ row }">
          <el-button text type="primary" size="small" @click="showDetail(row)">详情</el-button>
        </template>
      </el-table-column>
      <template #empty>
        <el-empty description="暂无订单数据" :image-size="80" />
      </template>
    </el-table>

    <!-- 分页 -->
    <div style="margin-top: 16px; display: flex; justify-content: flex-end">
      <el-pagination
        v-model:current-page="currentPage"
        v-model:page-size="pageSize"
        :total="total"
        :page-sizes="[10, 20, 50]"
        layout="total, sizes, prev, pager, next"
        @size-change="loadOrders"
        @current-change="loadOrders"
      />
    </div>

    <!-- 订单详情弹窗 -->
    <el-dialog v-model="showDetailDialog" title="订单详情" width="600px">
      <el-descriptions :column="2" border v-if="currentOrder">
        <el-descriptions-item label="订单号" :span="2">{{ currentOrder.order_no }}</el-descriptions-item>
        <el-descriptions-item label="用户">{{ currentOrder.username }}</el-descriptions-item>
        <el-descriptions-item label="类型">
          <el-tag :type="getOrderTypeTag(currentOrder.order_type)" size="small">
            {{ getOrderTypeText(currentOrder.order_type) }}
          </el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="金额">¥{{ Number(currentOrder.amount || 0).toFixed(2) }}</el-descriptions-item>
        <el-descriptions-item label="状态">
          <el-tag :type="getStatusType(currentOrder.status)" size="small">
            {{ getStatusText(currentOrder.status) }}
          </el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="支付方式">{{ getPayMethodText(currentOrder.payment_method) }}</el-descriptions-item>
        <el-descriptions-item label="创建时间">{{ currentOrder.create_datetime }}</el-descriptions-item>
        <el-descriptions-item label="说明" :span="2">{{ currentOrder.description || '-' }}</el-descriptions-item>
      </el-descriptions>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { getOrders, getOrderDetail } from '@/api/business'
import { isHandledError } from '@/api/request'
import { formatLocalDate } from '@/utils/date'

const orders = ref<any[]>([])
const loading = ref(false)
const currentPage = ref(1)
const pageSize = ref(10)
const total = ref(0)
const dateRange = ref<[Date, Date] | null>(null)
const showDetailDialog = ref(false)
const currentOrder = ref<any>(null)

const searchForm = reactive({ order_no: '', status: '' as string | number })

/** 状态样式 */
function getStatusType(status: number) {
  const map: Record<number, string> = { 0: 'info', 1: 'success', 2: 'info', 3: 'warning', 4: 'success' }
  return (map[status] || 'info') as any
}

/** 状态文本 */
function getStatusText(status: number) {
  const map: Record<number, string> = { 0: '待支付', 1: '已支付', 2: '已取消', 3: '已退款', 4: '已完成' }
  return map[status] || String(status)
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

/** 支付方式文本 */
function getPayMethodText(method: string) {
  const map: Record<string, string> = { wechat: '微信', alipay: '支付宝', balance: '余额' }
  return map[method] || '-'
}

/** 加载订单列表 */
async function loadOrders() {
  loading.value = true
  try {
    const params: any = {
      page: currentPage.value,
      limit: pageSize.value
    }
    // 后端 OrderFilter 支持 order_no（icontains）
    if (searchForm.order_no) params.order_no = searchForm.order_no
    if (searchForm.status !== '' && searchForm.status !== null) params.status = searchForm.status
    // 后端按 create_datetime 过滤，需传本地日期（不能用 toISOString，会前移一天）
    if (dateRange.value) {
      params.start_date = formatLocalDate(dateRange.value[0])
      params.end_date = formatLocalDate(dateRange.value[1])
    }

    const res = await getOrders(params)
    const data = res?.data || res
    orders.value = data?.items || data?.data || (Array.isArray(data) ? data : [])
    total.value = data?.total || (Array.isArray(data) ? data.length : 0)
  } catch (err) {
    console.error('加载订单列表失败:', err)
    if (!isHandledError(err)) ElMessage.error('加载订单列表失败')
  } finally {
    loading.value = false
  }
}

/** 重置搜索 */
function resetSearch() {
  searchForm.order_no = ''
  searchForm.status = ''
  dateRange.value = null
  currentPage.value = 1
  loadOrders()
}

/** 显示订单详情 */
async function showDetail(order: any) {
  try {
    const res = await getOrderDetail(order.id)
    currentOrder.value = res?.data || res || order
  } catch {
    currentOrder.value = order
  }
  showDetailDialog.value = true
}

onMounted(() => {
  loadOrders()
})
</script>
