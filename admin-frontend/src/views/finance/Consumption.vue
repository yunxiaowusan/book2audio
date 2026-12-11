<template>
  <div class="page-container">
    <!-- 搜索栏 -->
    <div class="search-bar">
      <el-input
        v-model="searchForm.user"
        placeholder="用户ID"
        prefix-icon="User"
        clearable
        style="width: 120px"
        @clear="loadRecords"
        @keyup.enter="loadRecords"
      />
      <el-date-picker
        v-model="dateRange"
        type="daterange"
        range-separator="至"
        start-placeholder="开始日期"
        end-placeholder="结束日期"
        style="width: 260px"
        @change="loadRecords"
      />
      <el-button type="primary" @click="loadRecords">
        <el-icon><Search /></el-icon>查询
      </el-button>
      <el-button @click="resetSearch">
        <el-icon><Refresh /></el-icon>重置
      </el-button>
    </div>

    <!-- 消费记录表格 -->
    <el-table
      :data="records"
      style="width: 100%"
      v-loading="loading"
      border
      stripe
      show-summary
      :summary-method="amountSummary"
    >
      <el-table-column prop="id" label="ID" width="70" align="center" />
      <el-table-column prop="username" label="用户" width="120" />
      <el-table-column prop="order_no" label="关联订单" width="200" show-overflow-tooltip />
      <el-table-column prop="amount" label="消费金额" width="120" align="right">
        <template #default="{ row }">
          <span style="color: var(--danger-color); font-weight: 600">-¥{{ Number(row.amount || 0).toFixed(2) }}</span>
        </template>
      </el-table-column>
      <el-table-column prop="balance_before" label="消费前余额" width="120" align="right">
        <template #default="{ row }">¥{{ Number(row.balance_before || 0).toFixed(2) }}</template>
      </el-table-column>
      <el-table-column prop="balance_after" label="消费后余额" width="120" align="right">
        <template #default="{ row }">¥{{ Number(row.balance_after || 0).toFixed(2) }}</template>
      </el-table-column>
      <el-table-column prop="description" label="消费说明" min-width="250" show-overflow-tooltip />
      <el-table-column prop="create_datetime" label="消费时间" width="180" />
      <template #empty>
        <el-empty description="暂无消费记录" :image-size="80" />
      </template>
    </el-table>

    <!-- 分页 -->
    <div style="margin-top: 16px; display: flex; justify-content: flex-end">
      <el-pagination
        v-model:current-page="currentPage"
        v-model:page-size="pageSize"
        :total="total"
        :page-sizes="[10, 20, 50, 100]"
        layout="total, sizes, prev, pager, next, jumper"
        @size-change="loadRecords"
        @current-change="loadRecords"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { getConsumptionRecords } from '@/api/finance'
import { isHandledError } from '@/api/request'
import { formatLocalDate } from '@/utils/date'

const records = ref<any[]>([])
const loading = ref(false)
const currentPage = ref(1)
// 与后端 CustomPagination 默认值保持一致（10）
const pageSize = ref(10)
const total = ref(0)
const dateRange = ref<[Date, Date] | null>(null)

const searchForm = reactive({ user: '' })

/**
 * 合计行
 *
 * amount 由 DRF 序列化为字符串，必须用 Number() 转换后再累加，否则合计为 0
 */
function amountSummary(param: { columns: any[]; data: any[] }) {
  const { columns, data } = param
  const amountIndex = columns.findIndex((col) => col.property === 'amount')
  const sums: string[] = columns.map((col, index) => {
    if (index === 0) return '合计'
    if (index !== amountIndex) return ''
    const total = data.reduce((acc, row) => acc + Number(row.amount || 0), 0)
    return `-¥${total.toFixed(2)}`
  })
  return sums
}

/** 加载消费记录 */
async function loadRecords() {
  loading.value = true
  try {
    const params: any = {
      page: currentPage.value,
      limit: pageSize.value
    }
    // 后端 ConsumptionRecordFilter 的字段名是 user（没有 type 字段）
    if (searchForm.user) params.user = searchForm.user
    // 后端按 create_datetime 过滤，需传本地日期
    if (dateRange.value) {
      params.start_date = formatLocalDate(dateRange.value[0])
      params.end_date = formatLocalDate(dateRange.value[1])
    }

    const res = await getConsumptionRecords(params)
    const data = res?.data || res
    records.value = data?.items || data?.data || (Array.isArray(data) ? data : [])
    total.value = data?.total || (Array.isArray(data) ? data.length : 0)
  } catch (err) {
    console.error('加载消费记录失败:', err)
    if (!isHandledError(err)) ElMessage.error('加载消费记录失败')
  } finally {
    loading.value = false
  }
}

/** 重置搜索 */
function resetSearch() {
  searchForm.user = ''
  dateRange.value = null
  currentPage.value = 1
  loadRecords()
}

onMounted(() => {
  loadRecords()
})
</script>
