<template>
  <div class="orders-page">
    <Header />

    <div class="orders-content">
      <el-card shadow="hover">
        <template #header>
          <div class="card-header">
            <span>订单记录</span>
            <el-radio-group v-model="orderType" @change="handleTypeChange">
              <el-radio-button value="all">全部</el-radio-button>
              <el-radio-button value="recharge">充值</el-radio-button>
              <el-radio-button value="consume">消费</el-radio-button>
            </el-radio-group>
          </div>
        </template>

        <!-- 错误态：说明原因 + 重试 -->
        <el-alert v-if="loadError" class="orders-alert" type="error" title="订单加载失败" :closable="false" show-icon>
          <template #default>
            <div class="alert-inner">
              <span>{{ loadError }}</span>
              <el-button size="small" :loading="loading" @click="loadOrders">重试</el-button>
            </div>
          </template>
        </el-alert>

        <!-- 表格：加载态 / 数据态 / 空态 -->
        <div v-loading="loading" class="orders-table">
          <el-table v-if="orders.length > 0" :data="orders" style="width: 100%">
            <el-table-column prop="order_no" label="订单号" width="200" />
            <el-table-column prop="order_type" label="类型" width="100" align="center">
              <template #default="{ row }">
                <el-tag :type="row.order_type === 'recharge' ? 'success' : 'warning'" size="small">
                  {{ orderTypeText(row.order_type) }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="amount" label="金额" width="120" align="right">
              <template #default="{ row }">
                <span :class="row.order_type === 'recharge' ? 'text-success' : 'text-danger'">
                  {{ row.order_type === 'recharge' ? '+' : '-' }}¥{{ formatAmount(row.amount) }}
                </span>
              </template>
            </el-table-column>
            <el-table-column prop="status" label="状态" width="100" align="center">
              <template #default="{ row }">
                <el-tag :type="getStatusTagType(row.status)" size="small">
                  {{ getStatusText(row.status) }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="payment_method" label="支付方式" width="100" align="center">
              <template #default="{ row }">
                {{ paymentMethodText(row.payment_method) }}
              </template>
            </el-table-column>
            <el-table-column prop="description" label="说明" min-width="160" show-overflow-tooltip />
            <el-table-column label="时间" width="180">
              <template #default="{ row }">
                {{ formatDateTime(row.create_datetime) }}
              </template>
            </el-table-column>
          </el-table>

          <el-empty
            v-else-if="!loading && !loadError"
            description="暂无订单记录，去「充值中心」下单后再来查看"
          />
        </div>

        <div v-if="total > 0" class="pagination">
          <el-pagination
            v-model:current-page="currentPage"
            v-model:page-size="pageSize"
            :total="total"
            :page-sizes="[10, 20, 50]"
            layout="total, sizes, prev, pager, next"
            @size-change="handleSizeChange"
            @current-change="handlePageChange"
          />
        </div>
      </el-card>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import Header from '@/components/Header.vue'
import { getUserOrders, type OrderItem } from '@/api/user'
import { isHandledError } from '@/api/request'

const orders = ref<OrderItem[]>([])
const loading = ref(false)
const loadError = ref('')
const orderType = ref('all')
const currentPage = ref(1)
const pageSize = ref(10)
const total = ref(0)

/** el-tag 可用类型 */
type TagType = 'primary' | 'success' | 'info' | 'warning' | 'danger'

/** 订单状态文案（后端返回数字状态） */
const STATUS_TEXT: Record<number, string> = {
  0: '待支付',
  1: '已支付',
  2: '已取消',
  3: '已退款',
  4: '已完成',
}

/** 订单状态标签色 */
const STATUS_TAG_TYPE: Record<number, TagType> = {
  0: 'warning',
  1: 'success',
  2: 'info',
  3: 'danger',
  4: 'success',
}

/** 状态文案 */
function getStatusText(status: number) {
  return STATUS_TEXT[Number(status)] ?? `状态${status}`
}

/** 状态标签色 */
function getStatusTagType(status: number): TagType {
  return STATUS_TAG_TYPE[Number(status)] ?? 'info'
}

/** 金额格式化（后端可能返回字符串） */
function formatAmount(amount: number | string) {
  return Number(amount ?? 0).toFixed(2)
}

/** 时间格式化：后端返回 ISO 字符串 → YYYY-MM-DD HH:mm:ss */
function formatDateTime(value: string | null | undefined) {
  if (!value) return '-'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  const pad = (n: number) => String(n).padStart(2, '0')
  return (
    `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ` +
    `${pad(date.getHours())}:${pad(date.getMinutes())}:${pad(date.getSeconds())}`
  )
}

/** 订单类型文案 */
function orderTypeText(type: string) {
  if (type === 'recharge') return '充值'
  if (type === 'tts_synthesis') return '合成'
  return '消费'
}

/** 支付方式文案 */
function paymentMethodText(method: string | null) {
  if (method === 'wechat') return '微信支付'
  if (method === 'alipay') return '支付宝'
  return method || '-'
}

/** 订单类型 → 后端过滤参数（服务端过滤，分页总数才准确） */
const ORDER_TYPE_PARAM: Record<string, 'recharge' | 'consumption' | undefined> = {
  all: undefined,
  recharge: 'recharge',
  consume: 'consumption',
}

/** 请求序号：丢弃过期响应，避免翻页竞态 */
let requestSeq = 0

/** 从错误响应中提取后端原因 */
function extractReason(error: unknown): string {
  const body = (error as { response?: { data?: unknown } })?.response?.data
  if (typeof body === 'string' && body.trim()) return body.trim()
  if (body && typeof body === 'object') {
    const obj = body as Record<string, unknown>
    for (const key of ['message', 'msg', 'detail', 'error']) {
      const value = obj[key]
      if (typeof value === 'string' && value.trim()) return value.trim()
    }
  }
  return ''
}

/** 加载订单 */
async function loadOrders() {
  const seq = ++requestSeq
  loading.value = true
  loadError.value = ''
  try {
    const res = await getUserOrders({
      page: currentPage.value,
      page_size: pageSize.value,
      order_type: ORDER_TYPE_PARAM[orderType.value],
    })
    if (seq !== requestSeq) return
    orders.value = res?.items ?? []
    total.value = Number(res?.total ?? 0)
  } catch (error) {
    if (seq !== requestSeq) return
    const reason = extractReason(error)
    loadError.value = reason ? `订单加载失败：${reason}` : '订单加载失败，请重试'
    // 拦截器已提示过的错误不再重复弹窗（错误详情仍通过 el-alert 展示）
    if (!isHandledError(error)) {
      ElMessage.error(loadError.value)
    }
  } finally {
    if (seq === requestSeq) loading.value = false
  }
}

/** 切换订单类型 */
function handleTypeChange() {
  currentPage.value = 1
  loadOrders()
}

/** 每页条数变化 */
function handleSizeChange() {
  currentPage.value = 1
  loadOrders()
}

/** 页码变化 */
function handlePageChange() {
  loadOrders()
}

onMounted(() => {
  loadOrders()
})
</script>

<style lang="scss" scoped>
.orders-page {
  min-height: 100vh;
  background: var(--bg-color);
  transition: background-color 0.3s;
}

.orders-content {
  max-width: 1200px;
  margin: 0 auto;
  padding: 24px;

  :deep(.el-card) {
    border-radius: 12px;
  }
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.orders-alert {
  margin-bottom: 16px;
}

.alert-inner {
  display: flex;
  align-items: center;
  gap: 8px;
}

.orders-table {
  min-height: 120px;
}

.text-success {
  color: var(--success-color);
}

.text-danger {
  color: var(--danger-color);
}

.pagination {
  margin-top: 24px;
  display: flex;
  justify-content: flex-end;
}
</style>
