<template>
  <el-dialog
    :model-value="visible"
    title="扫码支付"
    width="420px"
    :close-on-click-modal="false"
    @update:model-value="emit('update:visible', $event)"
    @close="handleClose"
  >
    <div class="pay-dialog">
      <!-- 支付金额 -->
      <div class="pay-amount-row">
        <span class="pay-label">支付金额</span>
        <span class="pay-amount">¥{{ amountText }}</span>
      </div>

      <!-- 二维码区域：加载 / 成功 / 空  三态 -->
      <div v-loading="loading" class="qr-box" element-loading-text="正在获取支付二维码">
        <el-skeleton v-if="loading" :rows="3" animated />
        <template v-else>
          <img v-if="qrUrl" :src="qrUrl" class="qr-image" alt="支付二维码" />
          <el-empty v-else :image-size="72" :description="qrError || '二维码不可用，请点击重试'" />
        </template>
      </div>

      <!-- 无二维码时的支付链接兜底 -->
      <div v-if="payUrl" class="pay-url">
        <el-link type="primary" :href="payUrl" target="_blank" rel="noopener noreferrer">
          打开{{ payMethod === 'wechat' ? '微信' : '支付宝' }}支付链接
        </el-link>
      </div>

      <!-- 支付状态 -->
      <div class="pay-status" role="status" aria-live="polite">
        <el-icon v-if="checking" class="is-loading"><Loading /></el-icon>
        <el-icon v-else-if="status === 'SUCCESS'" color="var(--success-color)"><CircleCheckFilled /></el-icon>
        <el-icon v-else-if="isFailed" color="var(--danger-color)"><CircleCloseFilled /></el-icon>
        <span>{{ statusText }}</span>
      </div>

      <!-- 失败原因 -->
      <el-alert v-if="errorText" class="pay-alert" type="error" :title="errorText" :closable="false" show-icon />

      <!-- 剩余等待时间 -->
      <div v-if="checking" class="pay-timer">剩余等待时间：{{ remainingText }}</div>

      <!-- 操作 -->
      <div class="pay-actions">
        <el-button v-if="canRetry" @click="retry">重试</el-button>
        <el-button v-if="canReorder" @click="handleReorder">重新下单</el-button>
        <el-button @click="handleClose">关闭</el-button>
      </div>
    </div>
  </el-dialog>
</template>

<script setup lang="ts">
import { ref, computed, watch, onUnmounted } from 'vue'
import { ElMessage } from 'element-plus'
import { Loading, CircleCheckFilled, CircleCloseFilled } from '@element-plus/icons-vue'
import {
  payRechargeOrder,
  getRechargeStatus,
  getRechargeQrBlob,
  type PayMethod,
  type RechargeOrderStatus,
} from '@/api/payment'
import { isHandledError } from '@/api/request'

const props = defineProps<{
  visible: boolean
  orderId: string
  /** 支付金额，单位：元 */
  amount: number
  payMethod: PayMethod
}>()

const emit = defineEmits<{
  'update:visible': [value: boolean]
/** 支付完成：paid=本次是否新入账，balance=后端最新余额（元） */
  paid: [result: { paid: boolean; balance: number }]
  reorder: []
}>()

/** 轮询间隔（毫秒） */
const POLL_INTERVAL = 3000
/** 轮询最长等待时间（毫秒）：15 分钟 */
const POLL_TIMEOUT = 15 * 60 * 1000
/** 最大轮询次数（兜底） */
const MAX_POLL_COUNT = 300
/** 连续轮询失败上限：达到后停止轮询并提示一次（轮询请求是静默请求，不会全局弹窗） */
const MAX_POLL_FAILURES = 3

/** 订单状态文案（后端返回字符串枚举） */
const STATUS_TEXT: Record<RechargeOrderStatus, string> = {
  CREATED: '等待扫码支付',
  PAYING: '支付处理中…',
  SUCCESS: '支付成功',
  FAILED: '支付失败',
  CLOSED: '订单已关闭',
}

const loading = ref(false)
const checking = ref(false)
const status = ref<RechargeOrderStatus | ''>('')
const qrUrl = ref('')
const payUrl = ref('')
const qrError = ref('')
const errorText = ref('')
const pollCount = ref(0)
/** 连续轮询失败次数 */
const pollFailures = ref(0)
const startedAt = ref(0)
const now = ref(0)
const paidEmitted = ref(false)
/** pay 接口返回 SUCCESS 时：结果待轮询确认 */
const confirming = ref(false)

let pollTimer: ReturnType<typeof setInterval> | null = null

/** 支付金额（单位：元） */
const amountText = computed(() => Number(props.amount || 0).toFixed(2))

/** 订单是否处于失败/关闭状态 */
const isFailed = computed(() => status.value === 'FAILED' || status.value === 'CLOSED')

/** 状态文案 */
const statusText = computed(() => {
  if (status.value) return STATUS_TEXT[status.value]
  if (confirming.value) return '正在确认支付结果…'
  if (loading.value) return '正在准备支付…'
  if (errorText.value) return '支付未完成'
  return '等待支付'
})

/** 剩余等待时间（mm:ss） */
const remainingText = computed(() => {
  if (!startedAt.value) return '15:00'
  const remain = Math.max(0, POLL_TIMEOUT - (now.value - startedAt.value))
  const minutes = Math.floor(remain / 60000)
  const seconds = Math.floor((remain % 60000) / 1000)
  return `${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}`
})

/** 是否展示重试按钮 */
const canRetry = computed(() => Boolean(errorText.value) || isFailed.value)

/** 是否展示重新下单按钮 */
const canReorder = computed(() => Boolean(errorText.value) || isFailed.value)

/** 安全解析 JSON 文本 */
function safeParse(text: string): unknown {
  try {
    return JSON.parse(text)
  } catch {
    return text
  }
}

/** 从响应体中提取后端返回的原因 */
function reasonFromBody(body: unknown): string {
  if (typeof body === 'string' && body.trim()) return body.trim()
  if (!body || typeof body !== 'object') return ''
  const obj = body as Record<string, unknown>
  for (const key of ['message', 'msg', 'detail', 'error']) {
    const value = obj[key]
    if (typeof value === 'string' && value.trim()) return value.trim()
    if (Array.isArray(value) && value.length > 0) {
      const first = value[0]
      if (first && typeof first === 'object') {
        const firstMsg = (first as Record<string, unknown>).msg
        if (typeof firstMsg === 'string' && firstMsg.trim()) return firstMsg.trim()
      }
    }
  }
  return ''
}

/** 从请求错误中提取后端原因 */
function extractReason(error: unknown): string {
  const body = (error as { response?: { data?: unknown } })?.response?.data
  return reasonFromBody(body)
}

/** 释放二维码对象 URL，避免内存泄漏 */
function revokeQr() {
  if (qrUrl.value) {
    URL.revokeObjectURL(qrUrl.value)
    qrUrl.value = ''
  }
}

/** 停止轮询 */
function stopPolling() {
  checking.value = false
  if (pollTimer) {
    clearInterval(pollTimer)
    pollTimer = null
  }
}

/** 重置内部状态 */
function resetState() {
  stopPolling()
  revokeQr()
  status.value = ''
  payUrl.value = ''
  qrError.value = ''
  errorText.value = ''
  pollCount.value = 0
  pollFailures.value = 0
  startedAt.value = 0
  now.value = 0
  paidEmitted.value = false
  confirming.value = false
}

/**
 * 处理支付成功
 * 唯一依据：轮询 GET /user/recharge/status 返回 status === 'SUCCESS'
 * paid=false 表示此前已入账（幂等），仍需通知父组件刷新余额
 */
function handleSuccess(result: { paid: boolean; balance: number }) {
  stopPolling()
  status.value = 'SUCCESS'
  errorText.value = ''
  qrError.value = ''
  confirming.value = false
  if (!paidEmitted.value) {
    paidEmitted.value = true
    emit('paid', result)
  }
}

/** 拉取支付二维码（PNG 二进制，需带 Authorization 头） */
async function loadQr(orderNo: string) {
  qrError.value = ''
  try {
    const blob = await getRechargeQrBlob(orderNo)
    if (!blob) {
      throw new Error('二维码内容为空')
    }
    if (blob.type && blob.type.includes('json')) {
      const text = await blob.text()
      throw new Error(reasonFromBody(safeParse(text)) || text || '二维码获取失败')
    }
    revokeQr()
    qrUrl.value = URL.createObjectURL(blob)
  } catch (error) {
    revokeQr()
    qrError.value = extractReason(error) || (error instanceof Error ? error.message : '') || '二维码获取失败，请重试'
    // 拦截器已提示过的错误不再重复弹窗
    if (!isHandledError(error)) {
      ElMessage.error(qrError.value)
    }
  }
}

/** 轮询支付状态（3 秒一次，最长 15 分钟 / 300 次） */
function startPolling(orderNo: string) {
  stopPolling()
  startedAt.value = Date.now()
  now.value = startedAt.value
  pollCount.value = 0
  pollFailures.value = 0
  checking.value = true
  pollTimer = setInterval(async () => {
    pollCount.value += 1
    now.value = Date.now()
    try {
      const res = await getRechargeStatus(orderNo)
      pollFailures.value = 0
      const next = res?.status
      if (next === 'SUCCESS') {
        handleSuccess({ paid: res?.paid === true, balance: Number(res?.balance ?? 0) })
        return
      }
      if (next === 'FAILED' || next === 'CLOSED') {
        stopPolling()
        status.value = next
        errorText.value = next === 'CLOSED' ? '订单已关闭，请重新下单' : '支付失败，请重试或重新下单'
        ElMessage.error(errorText.value)
        return
      }
      if ((next === 'CREATED' || next === 'PAYING') && !confirming.value) {
        status.value = next
      }
    } catch (error) {
      // 轮询是静默请求（拦截器不弹全局 toast），这里累计连续失败，
      // 达到上限才停止轮询并提示一次，避免每 3 秒刷屏
      pollFailures.value += 1
      if (pollFailures.value >= MAX_POLL_FAILURES) {
        stopPolling()
        errorText.value = '支付状态查询失败，请检查网络或重新登录后重试'
        ElMessage.error(errorText.value)
        return
      }
      console.warn('支付状态轮询失败（第 %d 次）：%s', pollFailures.value, extractReason(error))
    }

    // 超时保护
    if (pollCount.value >= MAX_POLL_COUNT || Date.now() - startedAt.value >= POLL_TIMEOUT) {
      stopPolling()
      errorText.value = '支付等待超时（15 分钟），请重新下单'
      ElMessage.error(errorText.value)
    }
  }, POLL_INTERVAL)
}

/** 初始化支付：发起支付 → 拉取二维码 → 启动轮询 */
async function initPayment(orderNo: string) {
  resetState()
  loading.value = true
  try {
    const pay = await payRechargeOrder(orderNo, props.payMethod)
    payUrl.value = pay?.pay_url || ''
    if (pay?.status === 'SUCCESS') {
      // 真实渠道 unified_order 成功时同样返回 SUCCESS，此时订单仍为 PAYING、余额未入账，
      // 因此这里只标记「待确认」，必须继续轮询 status 接口，不可视为支付完成
      confirming.value = true
    }
    if (pay?.status === 'FAILED') {
      errorText.value = pay.err_msg || pay.err_code || '支付发起失败，请重试'
      ElMessage.error(errorText.value)
      return
    }
    await loadQr(orderNo)
    startPolling(orderNo)
  } catch (error) {
    errorText.value = extractReason(error) || '支付发起失败，请重试'
    // 拦截器已提示过的错误不再重复弹窗
    if (!isHandledError(error)) {
      ElMessage.error(errorText.value)
    }
  } finally {
    loading.value = false
  }
}

/** 重试：重新发起支付并拉取二维码 */
async function retry() {
  if (!props.orderId) return
  await initPayment(props.orderId)
}

/** 请求父组件重新下单 */
function handleReorder() {
  emit('reorder')
}

/** 关闭弹窗 */
function handleClose() {
  stopPolling()
  revokeQr()
  emit('update:visible', false)
}

/** 依据「可见性 + 订单号」驱动支付流程生命周期 */
watch(
  () => [props.visible, props.orderId] as const,
  ([visible, orderId]) => {
    if (visible && orderId) {
      void initPayment(orderId)
    } else {
      resetState()
    }
  },
  { immediate: true },
)

onUnmounted(() => {
  stopPolling()
  revokeQr()
})
</script>

<style lang="scss" scoped>
.pay-dialog {
  text-align: center;
}

.pay-amount-row {
  display: flex;
  align-items: baseline;
  justify-content: center;
  gap: 8px;
  margin-bottom: 16px;
  color: var(--text-primary);

  .pay-label {
    font-size: 14px;
    color: var(--text-regular);
  }

  .pay-amount {
    font-size: 24px;
    font-weight: 600;
    color: var(--danger-color);
  }
}

.qr-box {
  min-height: 208px;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 16px;
  border-radius: 12px;
  background: var(--bg-card);
  border: 1px solid var(--border-lighter);
}

.qr-image {
  width: 200px;
  height: 200px;
  object-fit: contain;
}

.pay-url {
  margin-top: 16px;
}

.pay-status {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  margin-top: 16px;
  color: var(--text-regular);
}

.pay-alert {
  margin-top: 16px;
}

.pay-timer {
  margin-top: 8px;
  font-size: 13px;
  color: var(--text-secondary);
}

.pay-actions {
  display: flex;
  justify-content: center;
  gap: 8px;
  margin-top: 16px;
}
</style>
