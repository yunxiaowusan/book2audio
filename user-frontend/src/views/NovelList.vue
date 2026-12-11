<template>
  <div class="novel-list-page">
    <Header />

    <div class="novel-list-content">
      <el-card shadow="hover">
        <template #header>
          <div class="card-header">
            <span>我的小说</span>
            <div class="header-actions">
              <el-input v-model="keyword" placeholder="搜索小说" prefix-icon="Search" clearable style="width: 240px"
                @clear="handleSearch" @keyup.enter="handleSearch" />
              <el-button type="primary" @click="$router.push('/upload')">
                <el-icon><Upload /></el-icon>
                上传小说
              </el-button>
            </div>
          </div>
        </template>

        <el-table v-loading="loading" :data="pagedNovels" style="width: 100%">
          <el-table-column prop="title" label="书名" min-width="200">
            <template #default="{ row }">
              <el-link type="primary" @click="$router.push(`/synthesis/${row.id}`)">{{ row.title }}</el-link>
            </template>
          </el-table-column>
          <el-table-column prop="author" label="作者" width="120" />
          <el-table-column prop="chapter_count" label="章节数" width="100" align="center" />
          <el-table-column prop="status" label="状态" width="120" align="center">
            <template #default="{ row }">
              <el-tag :type="getStatusType(row.status)">{{ getStatusText(row.status) }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="create_datetime" label="上传时间" width="180" />
          <el-table-column label="操作" width="240" align="center">
            <template #default="{ row }">
              <el-button text type="primary" @click="$router.push(`/synthesis/${row.id}`)">合成</el-button>
              <el-button text type="success" @click="$router.push(`/novels/${row.id}`)">详情</el-button>
              <el-button text type="danger" @click="handleDelete(row)">删除</el-button>
            </template>
          </el-table-column>

          <template #empty>
            <el-empty v-if="loadError" description="加载失败，请重试" :image-size="80">
              <el-button type="primary" :loading="loading" @click="loadNovels">重试</el-button>
            </el-empty>
            <el-empty
              v-else
              :description="allNovels.length === 0 ? '还没有小说，上传一本开始创作吧' : '没有找到匹配的小说'"
              :image-size="80"
            >
              <el-button v-if="allNovels.length === 0" type="primary" @click="$router.push('/upload')">
                上传小说
              </el-button>
            </el-empty>
          </template>
        </el-table>

        <div v-if="filteredNovels.length > 0" class="pagination">
          <el-pagination
            v-model:current-page="currentPage"
            v-model:page-size="pageSize"
            :total="filteredNovels.length"
            :page-sizes="[10, 20, 50]"
            layout="total, sizes, prev, pager, next"
            @size-change="handleSizeChange"
          />
        </div>
      </el-card>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch, onMounted } from 'vue'
import { ElMessageBox, ElMessage } from 'element-plus'
import Header from '@/components/Header.vue'
import { getNovelList, deleteNovel } from '@/api/novel'
import { isHandledError } from '@/api/request'

const allNovels = ref<Record<string, unknown>[]>([])
const loading = ref(false)
const loadError = ref(false)
const keyword = ref('')
const currentPage = ref(1)
const pageSize = ref(10)

/**
 * 关键字过滤
 * 后端 GET /api/novels 不接受 page / page_size / keyword 参数（一次性返回全量），
 * 因此分页与搜索在前端本地完成，避免出现「翻页无效 / 搜索无结果」
 */
const filteredNovels = computed(() => {
  const key = keyword.value.trim().toLowerCase()
  if (!key) return allNovels.value

  return allNovels.value.filter((item) => {
    const title = typeof item.title === 'string' ? item.title : ''
    const author = typeof item.author === 'string' ? item.author : ''
    return title.toLowerCase().includes(key) || author.toLowerCase().includes(key)
  })
})

/** 当前页展示的小说 */
const pagedNovels = computed(() => {
  const start = (currentPage.value - 1) * pageSize.value
  return filteredNovels.value.slice(start, start + pageSize.value)
})

/** 获取状态类型 */
function getStatusType(status: string) {
  const map: Record<string, string> = {
    uploaded: 'info',
    analyzing: 'warning',
    analyzed: 'success',
    synthesizing: 'warning',
    completed: 'success',
  }
  return (map[status] || 'info') as 'info' | 'warning' | 'success'
}

/** 获取状态文本 */
function getStatusText(status: string) {
  const map: Record<string, string> = {
    uploaded: '已上传',
    analyzing: '分析中',
    analyzed: '已分析',
    synthesizing: '合成中',
    completed: '已完成',
  }
  return map[status] || status
}

/** 加载小说列表 */
async function loadNovels() {
  loading.value = true
  loadError.value = false
  try {
    const res = await getNovelList()
    const payload =
      res && typeof res === 'object' && !Array.isArray(res) && 'data' in res
        ? (res as { data: unknown }).data
        : res

    const list = Array.isArray(payload)
      ? payload
      : payload && typeof payload === 'object' && Array.isArray((payload as { items?: unknown }).items)
        ? (payload as { items: unknown[] }).items
        : []

    allNovels.value = list.filter(
      (item): item is Record<string, unknown> => !!item && typeof item === 'object'
    )
    clampCurrentPage()
  } catch (error) {
    loadError.value = true
    // 拦截器已提示过的错误不再重复弹窗
    if (!isHandledError(error)) {
      ElMessage.error('加载小说列表失败，请重试')
    }
  } finally {
    loading.value = false
  }
}

/** 删除小说 */
async function handleDelete(novel: Record<string, unknown>) {
  try {
    await ElMessageBox.confirm('确定删除该小说？删除后不可恢复', '确认删除', { type: 'warning' })
  } catch {
    return // 用户取消
  }

  try {
    await deleteNovel(novel.id as string)
    ElMessage.success('删除成功')
    await loadNovels()
  } catch (error) {
    // 拦截器已提示过的错误不再重复弹窗
    if (!isHandledError(error)) {
      ElMessage.error('删除失败，请重试')
    }
  }
}

/** 每页条数变化后回到第一页 */
function handleSizeChange() {
  currentPage.value = 1
}

/** 触发搜索（前端本地过滤，仅需回到第一页） */
function handleSearch() {
  currentPage.value = 1
}

/** 保证页码不超过总页数 */
function clampCurrentPage() {
  const maxPage = Math.max(1, Math.ceil(filteredNovels.value.length / pageSize.value))
  if (currentPage.value > maxPage) {
    currentPage.value = maxPage
  }
}

// 搜索条件变化后回到第一页
watch(keyword, () => {
  currentPage.value = 1
})

onMounted(() => {
  loadNovels()
})
</script>

<style lang="scss" scoped>
.novel-list-page {
  min-height: 100vh;
  background: var(--bg-color, #f5f7fa);
  transition: background-color 0.3s;
}

.novel-list-content {
  max-width: 1200px;
  margin: 0 auto;
  padding: 24px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.header-actions {
  display: flex;
  gap: 12px;
}

.pagination {
  margin-top: 24px;
  display: flex;
  justify-content: flex-end;
}
</style>
