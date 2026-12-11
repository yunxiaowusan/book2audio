<template>
  <div class="recharge-page">
    <Header />

    <div class="recharge-content">
      <el-card shadow="hover">
        <template #header>
          <span>充值中心</span>
        </template>

        <!-- 当前余额 -->
        <div v-loading="balanceLoading" class="current-balance">
          <span class="label">当前余额</span>
          <span class="value">¥{{ userStore.balance.toFixed(2) }}</span>
        </div>

        <!-- 充值金额选择 -->
        <div class="amount-section">
          <h3>选择充值金额</h3>
          <div class="amount-grid">
            <div v-for="item in amountOptions" :key="item.value"
              :class="['amount-card', { active: selectedAmount === item.value, hot: item.hot }]"
              @click="selectedAmount = item.value">
              <span class="amount">{{ item.label }}</span>
              <span v-if="item.hot" class="hot-tag">热门</span>
            </div>
          </div>

          <div class="custom-amount">
            <span>自定义金额：</span>
            <el-input-number v-model="customAmount" :min="1" :max="10000" :step="10"
              @change="selectedAmount = 0" />
            <span class="unit">元</span>
          </div>
        </div>

        <!-- 支付方式 -->
        <div class="payment-section">
          <h3>选择支付方式</h3>
          <div class="payment-methods">
            <div :class="['payment-card', { active: payMethod === 'wechat' }]" @click="payMethod = 'wechat'">
              <div class="payment-icon wechat">
                <el-icon :size="32"><ChatDotRound /></el-icon>
              </div>
              <span>微信支付</span>
            </div>
            <div :class="['payment-card', { active: payMethod === 'alipay' }]" @click="payMethod = 'alipay'">
              <div class="payment-icon alipay">
                <el-icon :size="32"><Wallet /></el-icon>
              </div>
              <span>支付宝</span>
            </div>
          </div>
        </div>

        <!-- 支付按钮 -->
        <div class="pay-action">
          <el-button type="primary" size="large" :loading="paying" @click="handlePay">
            立即支付 ¥{{ payAmount.toFixed(2) }}
          </el-button>
        </div>
      </el-card>

      <!-- 支付弹窗 -->
      <PayDialog
        v-model:visible="showPayDialog"
        :order-id="currentOrderNo"
        :amount="payAmount"
        :pay-method="payMethod"
        @paid="handlePaySuccess"
        @reorder="handleReorder"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { useUserStore } from '@/store'
import Header from '@/components/Header.vue'
import PayDialog from '@/components/PayDialog.vue'
import { createRechargeOrder } from '@/api/payment'
import { isHandledError } from '@/api/request'

const userStore = useUserStore()

const selectedAmount = ref(50)
const customAmount = ref(100)
const payMethod = ref<'wechat' | 'alipay'>('wechat')
const paying = ref(false)
const showPayDialog = ref(false)
const currentOrderNo = ref('')
const balanceLoading = ref(true)

const amountOptions = [
  { value: 10, label: '10 元' },
  { value: 30, label: '30 元' },
  { value: 50, label: '50 元', hot: true },
  { value: 100, label: '100 元', hot: true },
  { value: 200, label: '200 元' },
  { value: 500, label: '500 元' },
]

/** 实际支付金额 */
const payAmount = computed(() => {
  return selectedAmount.value || customAmount.value
})

/** 从错误响应中提取后端原因 */
function extractReason(error: unknown): string {
  const body = (error as { response?: { data?: unknown } })?.response?.data
  if (typeof body === 'string' && body.trim()) return body.trim()
  if (body && typeof body === 'object') {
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
  }
  return ''
}

/** 下单失败提示（区分 400 金额非法 / 503 渠道未配置） */
function describeOrderError(error: unknown): string {
  const status = (error as { response?: { status?: number } })?.response?.status
  const reason = extractReason(error)
  if (status === 503) return `支付渠道未配置或暂不可用${reason ? '：' + reason : ''}`
  if (status === 400) return `充值金额不合法${reason ? '：' + reason : ''}`
  return reason ? `充值下单失败：${reason}` : '充值下单失败，请稍后重试'
}

/** 发起支付（下单，金额单位：元） */
async function handlePay() {
  const amount = Number(payAmount.value)
  if (!Number.isFinite(amount) || amount <= 0) {
    ElMessage.warning('请选择或输入充值金额')
    return
  }
  if (amount > 10000) {
    ElMessage.warning('单笔充值金额不能超过 10000 元')
    return
  }

  paying.value = true
  try {
    const res = await createRechargeOrder(amount, payMethod.value)
    if (!res?.order_no) {
      ElMessage.error('充值下单失败：后端未返回订单号')
      return
    }
    currentOrderNo.value = res.order_no
    showPayDialog.value = true
  } catch (error) {
    // 拦截器已提示过的错误不再重复弹窗
    if (!isHandledError(error)) {
      ElMessage.error(describeOrderError(error))
    }
  } finally {
    paying.value = false
  }
}

/**
 * 支付完成回调
 * 判定依据为轮询结果：paid=true 本次新入账；paid=false 此前已入账（幂等）
 * 余额以服务端为准，不做本地累加
 */
async function handlePaySuccess(result: { paid: boolean; balance: number }) {
  await userStore.fetchUserInfo()
  ElMessage.success(result?.paid ? '支付成功' : '支付已完成')
  showPayDialog.value = false
}

/** 重新下单 */
async function handleReorder() {
  showPayDialog.value = false
  await handlePay()
}

onMounted(async () => {
  balanceLoading.value = true
  await userStore.fetchUserInfo()
  balanceLoading.value = false
})
</script>

<style lang="scss" scoped>
.recharge-page {
  min-height: 100vh;
  background: var(--bg-color);
  transition: background-color 0.3s;
}

.recharge-content {
  max-width: 600px;
  margin: 0 auto;
  padding: 24px;

  :deep(.el-card) {
    border-radius: 12px;
  }
}

.current-balance {
  text-align: center;
  padding: 24px;
  background: linear-gradient(135deg, var(--primary-color), var(--success-color));
  border-radius: 12px;
  color: var(--el-color-white, #fff);
  margin-bottom: 32px;

  .label {
    display: block;
    font-size: 14px;
    opacity: 0.8;
    margin-bottom: 8px;
  }

  .value {
    font-size: 36px;
    font-weight: 600;
  }
}

.amount-section,
.payment-section {
  margin-bottom: 32px;

  h3 {
    font-size: 16px;
    margin-bottom: 16px;
    color: var(--text-primary);
  }
}

.amount-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12px;
}

.amount-card {
  position: relative;
  padding: 16px;
  text-align: center;
  border: 2px solid var(--border-light);
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.2s;
  color: var(--text-primary);

  &:hover {
    border-color: var(--primary-color);
  }

  &.active {
    border-color: var(--primary-color);
    background: var(--el-color-primary-light-9);
    color: var(--primary-color);
    font-weight: 600;
  }

  .hot-tag {
    position: absolute;
    top: -8px;
    right: -8px;
    background: var(--danger-color);
    color: var(--el-color-white, #fff);
    font-size: 12px;
    padding: 2px 8px;
    border-radius: 10px;
  }
}

.custom-amount {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-top: 16px;
  color: var(--text-regular);

  .unit {
    color: var(--text-secondary);
  }
}

.payment-methods {
  display: flex;
  gap: 16px;
}

.payment-card {
  flex: 1;
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 16px;
  border: 2px solid var(--border-light);
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.2s;
  color: var(--text-primary);

  &:hover {
    border-color: var(--primary-color);
  }

  &.active {
    border-color: var(--primary-color);
    background: var(--el-color-primary-light-9);
  }

  .payment-icon {
    width: 48px;
    height: 48px;
    border-radius: 8px;
    display: flex;
    align-items: center;
    justify-content: center;
    color: var(--el-color-white, #fff);

    &.wechat {
      background: #07c160;
    }

    &.alipay {
      background: #1677ff;
    }
  }
}

.pay-action {
  text-align: center;
  margin-top: 32px;
}
</style>
