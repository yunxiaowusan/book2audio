<template>
  <div class="page-container">
    <!-- 搜索栏 -->
    <div class="search-bar">
      <el-input
        v-model="searchForm.keyword"
        placeholder="搜索用户名/姓名"
        prefix-icon="Search"
        clearable
        style="width: 200px"
        @clear="loadVerifications"
        @keyup.enter="loadVerifications"
      />
      <el-select v-model="searchForm.status" placeholder="状态" clearable style="width: 120px" @change="loadVerifications">
        <el-option label="待审核" :value="0" />
        <el-option label="已通过" :value="1" />
        <el-option label="已拒绝" :value="2" />
      </el-select>
      <el-button type="primary" @click="loadVerifications">
        <el-icon><Search /></el-icon>查询
      </el-button>
      <el-button @click="resetSearch">
        <el-icon><Refresh /></el-icon>重置
      </el-button>
    </div>

    <!-- 认证列表 -->
    <el-table :data="verifications" style="width: 100%" v-loading="loading" border stripe>
      <el-table-column prop="id" label="ID" width="70" align="center" />
      <el-table-column prop="username" label="用户" width="120" />
      <el-table-column prop="real_name" label="真实姓名" width="120" />
      <el-table-column prop="id_card" label="身份证号" width="200" />
      <el-table-column prop="id_card_front" label="正面照片" width="100" align="center">
        <template #default="{ row }">
          <el-button v-if="row.id_card_front" text type="primary" size="small" @click="previewImage(row.id_card_front)">查看</el-button>
          <span v-else style="color: var(--text-secondary); font-size: 12px">无</span>
        </template>
      </el-table-column>
      <el-table-column prop="id_card_back" label="反面照片" width="100" align="center">
        <template #default="{ row }">
          <el-button v-if="row.id_card_back" text type="primary" size="small" @click="previewImage(row.id_card_back)">查看</el-button>
          <span v-else style="color: var(--text-secondary); font-size: 12px">无</span>
        </template>
      </el-table-column>
      <el-table-column prop="status" label="状态" width="100" align="center">
        <template #default="{ row }">
          <el-tag :type="getStatusType(row.status)" size="small">{{ getStatusText(row.status) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="create_datetime" label="提交时间" width="180" />
      <el-table-column prop="reviewed_at" label="审核时间" width="180" />
      <el-table-column prop="reviewer_name" label="审核人" width="120" />
      <el-table-column label="操作" width="180" align="center" fixed="right">
        <template #default="{ row }">
          <template v-if="row.status === 0">
            <el-button text type="success" size="small" @click="handleApprove(row)">通过</el-button>
            <el-button text type="danger" size="small" @click="handleReject(row)">拒绝</el-button>
          </template>
          <span v-else style="color: var(--text-secondary); font-size: 12px">已审核</span>
        </template>
      </el-table-column>
      <template #empty>
        <el-empty description="暂无实名认证数据" :image-size="80" />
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
        @size-change="loadVerifications"
        @current-change="loadVerifications"
      />
    </div>

    <!-- 图片预览 -->
    <el-dialog v-model="showImagePreview" title="证件照片" width="600px">
      <div style="text-align: center">
        <img :src="previewImageUrl" style="max-width: 100%; max-height: 400px" alt="证件照片" />
      </div>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { ElMessageBox, ElMessage } from 'element-plus'
import { getVerifications, approveVerification, rejectVerification } from '@/api/business'
import { isHandledError } from '@/api/request'

const verifications = ref<any[]>([])
const loading = ref(false)
const currentPage = ref(1)
const pageSize = ref(10)
const total = ref(0)
const showImagePreview = ref(false)
const previewImageUrl = ref('')

const searchForm = reactive({ keyword: '', status: '' as string | number })

/** 状态样式（后端 status: 0=待审核, 1=已通过, 2=已拒绝） */
function getStatusType(status: number) {
  const map: Record<number, string> = { 0: 'warning', 1: 'success', 2: 'danger' }
  return (map[status] || 'info') as any
}

/** 状态文本 */
function getStatusText(status: number) {
  const map: Record<number, string> = { 0: '待审核', 1: '已通过', 2: '已拒绝' }
  return map[status] || String(status)
}

/** 加载认证列表 */
async function loadVerifications() {
  loading.value = true
  try {
    const res = await getVerifications({
      page: currentPage.value,
      limit: pageSize.value,
      status: searchForm.status !== '' ? searchForm.status : undefined,
      search: searchForm.keyword || undefined
    })
    const data = res?.data || res
    verifications.value = data?.items || data?.data || (Array.isArray(data) ? data : [])
    total.value = data?.total || (Array.isArray(data) ? data.length : 0)
  } catch (err) {
    console.error('加载实名认证列表失败:', err)
    if (!isHandledError(err)) ElMessage.error('加载实名认证列表失败')
  } finally {
    loading.value = false
  }
}

/** 重置搜索 */
function resetSearch() {
  searchForm.keyword = ''
  searchForm.status = ''
  currentPage.value = 1
  loadVerifications()
}

/** 预览图片（兼容相对路径和完整 URL） */
function previewImage(url: string) {
  if (!url) return
  // 证件照走 Django 的媒体服务（/media/...），不在 /api 前缀下
  if (url.startsWith('http://') || url.startsWith('https://')) {
    previewImageUrl.value = url
  } else {
    previewImageUrl.value = `/media${url.startsWith('/') ? '' : '/'}${url}`
  }
  showImagePreview.value = true
}

/** 通过认证 */
async function handleApprove(item: any) {
  try {
    await ElMessageBox.confirm('确定通过该用户的实名认证？', '审核确认', { type: 'success' })
    await approveVerification(item.id)
    ElMessage.success('审核通过')
    loadVerifications()
  } catch {
    // 用户取消
  }
}

/** 拒绝认证 */
async function handleReject(item: any) {
  try {
    const { value: reason } = await ElMessageBox.prompt('请输入拒绝原因', '审核拒绝', {
      confirmButtonText: '确认拒绝',
      cancelButtonText: '取消',
      inputPattern: /.+/,
      inputErrorMessage: '拒绝原因不能为空',
      type: 'warning'
    })
    await rejectVerification(item.id, reason)
    ElMessage.success('已拒绝')
    loadVerifications()
  } catch {
    // 用户取消
  }
}

onMounted(() => {
  loadVerifications()
})
</script>
