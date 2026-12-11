<template>
  <div class="page-container">
    <!-- 搜索栏 -->
    <div class="search-bar">
      <el-input
        v-model="searchForm.keyword"
        placeholder="操作人/路径/IP"
        prefix-icon="Search"
        clearable
        style="width: 180px"
        @clear="loadLogs"
        @keyup.enter="loadLogs"
      />
      <el-select v-model="searchForm.request_modular" placeholder="模块" clearable style="width: 140px" @change="loadLogs">
        <el-option label="前端用户" value="前端用户" />
        <el-option label="管理员表" value="管理员表" />
        <el-option label="角色表" value="角色表" />
        <el-option label="菜单表" value="菜单表" />
        <el-option label="操作日志" value="操作日志" />
        <el-option label="订单表" value="订单表" />
        <el-option label="消费记录" value="消费记录" />
        <el-option label="充值记录" value="充值记录" />
        <el-option label="小说表" value="小说表" />
        <el-option label="章节表" value="章节表" />
        <el-option label="人物角色表" value="人物角色表" />
        <el-option label="音色表" value="音色表" />
      </el-select>
      <el-select v-model="searchForm.request_method" placeholder="请求方式" clearable style="width: 120px" @change="loadLogs">
        <el-option label="GET" value="GET" />
        <el-option label="POST" value="POST" />
        <el-option label="PUT" value="PUT" />
        <el-option label="PATCH" value="PATCH" />
        <el-option label="DELETE" value="DELETE" />
      </el-select>
      <el-date-picker
        v-model="dateRange"
        type="daterange"
        range-separator="至"
        start-placeholder="开始日期"
        end-placeholder="结束日期"
        style="width: 260px"
        @change="loadLogs"
      />
      <el-button type="primary" @click="loadLogs">
        <el-icon><Search /></el-icon>查询
      </el-button>
      <el-button @click="resetSearch">
        <el-icon><Refresh /></el-icon>重置
      </el-button>
    </div>

    <!-- 操作日志表格 -->
    <el-table :data="logs" style="width: 100%" v-loading="loading" border stripe>
      <el-table-column prop="id" label="ID" width="70" align="center" />
      <el-table-column prop="creator" label="操作人" width="120">
        <template #default="{ row }">
          <span v-if="row.creator">{{ String(row.creator).slice(0, 8) }}...</span>
          <span v-else style="color: var(--text-secondary); font-size: 12px">-</span>
        </template>
      </el-table-column>
      <el-table-column prop="request_modular" label="模块" width="100" align="center">
        <template #default="{ row }">
          <el-tag size="small">{{ getModuleText(row.request_modular) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="request_method" label="操作类型" width="100" align="center">
        <template #default="{ row }">
          <el-tag :type="getActionType(row.request_method)" size="small">{{ getActionText(row.request_method) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="request_msg" label="操作详情" min-width="200" show-overflow-tooltip />
      <el-table-column prop="request_ip" label="IP 地址" width="140" />
      <el-table-column prop="create_datetime" label="操作时间" width="180" />
      <template #empty>
        <el-empty description="暂无操作日志" :image-size="80" />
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
        @size-change="loadLogs"
        @current-change="loadLogs"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { getOperationLogs } from '@/api/system'
import { isHandledError } from '@/api/request'
import { formatLocalDate } from '@/utils/date'

const logs = ref<any[]>([])
const loading = ref(false)
const currentPage = ref(1)
// 与后端 CustomPagination 默认值保持一致（10）
const pageSize = ref(10)
const total = ref(0)
const dateRange = ref<[Date, Date] | null>(null)

const searchForm = reactive({
  keyword: '',
  request_modular: '',
  request_method: ''
})

/**
 * 获取模块文本
 *
 * 后端中间件写入的 request_modular 是模型的 verbose_name（中文），不是英文标识
 */
function getModuleText(module: string) {
  const map: Record<string, string> = {
    '前端用户': '用户管理', '管理员表': '管理员', '角色表': '角色管理',
    '菜单表': '菜单管理', '操作日志': '操作日志', '订单表': '订单管理',
    '消费记录': '消费记录', '充值记录': '充值记录', '小说表': '小说管理',
    '章节表': '章节管理', '人物角色表': '人物角色', '音色表': '音色管理'
  }
  return map[module] || module || '-'
}

/** 获取请求方式样式 */
function getActionType(action: string) {
  const map: Record<string, string> = {
    GET: 'info', POST: 'success', PUT: 'warning', PATCH: 'warning', DELETE: 'danger'
  }
  return (map[action] || 'info') as any
}

/** 获取请求方式文本 */
function getActionText(action: string) {
  const map: Record<string, string> = {
    GET: '查询', POST: '新增/提交', PUT: '修改', PATCH: '部分修改', DELETE: '删除'
  }
  return map[action] || action || '-'
}

/** 加载日志列表 */
async function loadLogs() {
  loading.value = true
  try {
    const params: any = {
      page: currentPage.value,
      limit: pageSize.value
    }
    // 后端 search_fields：request_path / request_ip / request_msg / request_modular / creator__username
    if (searchForm.keyword) params.search = searchForm.keyword
    if (searchForm.request_modular) params.request_modular = searchForm.request_modular
    if (searchForm.request_method) params.request_method = searchForm.request_method
    // 后端按 create_datetime 过滤，end_date 含当天，需传本地日期
    if (dateRange.value) {
      params.start_date = formatLocalDate(dateRange.value[0])
      params.end_date = formatLocalDate(dateRange.value[1])
    }

    const res = await getOperationLogs(params) as any
    const data = res?.data || res
    logs.value = data?.items || data?.data || data?.results || (Array.isArray(data) ? data : [])
    total.value = data?.total || (Array.isArray(data) ? data.length : 0)
  } catch (err) {
    console.error('加载操作日志失败:', err)
    if (!isHandledError(err)) ElMessage.error('加载操作日志失败')
  } finally {
    loading.value = false
  }
}

/** 重置搜索 */
function resetSearch() {
  Object.assign(searchForm, { keyword: '', request_modular: '', request_method: '' })
  dateRange.value = null
  currentPage.value = 1
  loadLogs()
}

onMounted(() => {
  loadLogs()
})
</script>
