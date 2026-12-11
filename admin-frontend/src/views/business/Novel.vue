<template>
  <div class="page-container">
    <!-- 搜索栏 -->
    <div class="search-bar">
      <el-input
        v-model="searchForm.keyword"
        placeholder="搜索小说名/作者"
        prefix-icon="Search"
        clearable
        style="width: 240px"
        @clear="loadNovels"
        @keyup.enter="loadNovels"
      />
      <el-select v-model="searchForm.status" placeholder="状态筛选" clearable style="width: 120px" @change="loadNovels">
        <el-option label="已上传" value="uploaded" />
        <el-option label="分析中" value="analyzing" />
        <el-option label="已分析" value="analyzed" />
        <el-option label="结构化中" value="structuring" />
        <el-option label="合成中" value="synthesizing" />
        <el-option label="已完成" value="completed" />
        <el-option label="处理失败" value="failed" />
      </el-select>
      <el-button type="primary" @click="loadNovels">
        <el-icon><Search /></el-icon>查询
      </el-button>
      <el-button @click="resetSearch">
        <el-icon><Refresh /></el-icon>重置
      </el-button>
    </div>

    <!-- 小说表格 -->
    <el-table :data="novels" style="width: 100%" v-loading="loading" border stripe>
      <el-table-column prop="id" label="ID" width="80" align="center" />
      <el-table-column prop="title" label="书名" min-width="200" show-overflow-tooltip />
      <el-table-column prop="author" label="作者" width="120" />
      <el-table-column prop="owner_name" label="上传用户" width="120" />
      <el-table-column prop="chapter_count" label="章节数" width="90" align="center" />
      <el-table-column prop="character_count" label="角色数" width="90" align="center" />
      <el-table-column prop="status" label="状态" width="100" align="center">
        <template #default="{ row }">
          <el-tag :type="getStatusType(row.status)" size="small">{{ getStatusText(row.status) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="create_datetime" label="上传时间" width="180" />
      <el-table-column label="操作" width="200" align="center" fixed="right">
        <template #default="{ row }">
          <el-button text type="primary" size="small" @click="showChapters(row)">章节</el-button>
          <el-button text type="primary" size="small" @click="showCharacters(row)">人物</el-button>
          <el-button text type="danger" size="small" @click="handleDelete(row)">删除</el-button>
        </template>
      </el-table-column>
      <template #empty>
        <el-empty description="暂无小说数据" :image-size="80" />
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
        @size-change="loadNovels"
        @current-change="loadNovels"
      />
    </div>

    <!-- 章节详情抽屉 -->
    <el-drawer v-model="showChapterDrawer" :title="`${currentNovel?.title} - 章节列表`" size="600px">
      <el-table :data="chapters" style="width: 100%" v-loading="chaptersLoading" border>
        <el-table-column prop="chapter_index" label="序号" width="70" align="center" />
        <el-table-column prop="title" label="章节标题" min-width="200" show-overflow-tooltip />
        <el-table-column prop="char_count" label="字数" width="90" align="center" />
        <el-table-column prop="synthesis_status" label="状态" width="100" align="center">
          <template #default="{ row }">
            <el-tag :type="row.synthesis_status === 'completed' ? 'success' : 'info'" size="small">
              {{ row.synthesis_status === 'completed' ? '已合成' : '待合成' }}
            </el-tag>
          </template>
        </el-table-column>
        <template #empty>
          <el-empty description="暂无章节数据" :image-size="80" />
        </template>
      </el-table>
    </el-drawer>

    <!-- 人物列表抽屉 -->
    <el-drawer v-model="showCharacterDrawer" :title="`${currentNovel?.title} - 人物列表`" size="600px">
      <el-table :data="characters" style="width: 100%" v-loading="charactersLoading" border>
        <el-table-column prop="name" label="角色名" width="120" />
        <el-table-column prop="description" label="描述" min-width="200" show-overflow-tooltip />
        <el-table-column prop="role_type" label="类型" width="100" align="center">
          <template #default="{ row }">
            <el-tag size="small">{{ row.role_type === 'narrator' ? '旁白' : '角色' }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="primary_voice_id" label="首选音色" width="150" show-overflow-tooltip />
        <el-table-column prop="alternative_voice_id" label="备选音色" width="150" show-overflow-tooltip />
        <template #empty>
          <el-empty description="暂无人物数据" :image-size="80" />
        </template>
      </el-table>
    </el-drawer>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { ElMessageBox, ElMessage } from 'element-plus'
import { getNovels, getNovelChapters, getNovelCharacters, deleteNovel } from '@/api/business'
import { isHandledError } from '@/api/request'

const novels = ref<any[]>([])
const loading = ref(false)
const currentPage = ref(1)
const pageSize = ref(10)
const total = ref(0)

const searchForm = reactive({ keyword: '', status: '' })

// 章节抽屉
const showChapterDrawer = ref(false)
const chapters = ref<any[]>([])
const chaptersLoading = ref(false)
const currentNovel = ref<any>(null)

// 人物抽屉
const showCharacterDrawer = ref(false)
const characters = ref<any[]>([])
const charactersLoading = ref(false)

/** 状态样式映射（对齐后端 Novel.STATUS_CHOICES） */
function getStatusType(status: string) {
  const map: Record<string, string> = {
    uploaded: 'info', analyzing: 'warning', analyzed: '', structuring: 'warning',
    synthesizing: 'warning', completed: 'success', failed: 'danger'
  }
  return (map[status] || 'info') as any
}

/** 状态文本映射 */
function getStatusText(status: string) {
  const map: Record<string, string> = {
    uploaded: '已上传', analyzing: '分析中', analyzed: '已分析', structuring: '结构化中',
    synthesizing: '合成中', completed: '已完成', failed: '处理失败'
  }
  return map[status] || status
}

/** 加载小说列表 */
async function loadNovels() {
  loading.value = true
  try {
    const res = await getNovels({
      page: currentPage.value,
      limit: pageSize.value,
      // 后端 SearchFilter 使用 search 参数（覆盖 title/author/owner__username）
      search: searchForm.keyword || undefined,
      status: searchForm.status || undefined
    })
    const data = res?.data || res
    novels.value = data?.items || data?.data || (Array.isArray(data) ? data : [])
    total.value = data?.total || (Array.isArray(data) ? data.length : 0)
  } catch (err) {
    console.error('加载小说列表失败:', err)
    if (!isHandledError(err)) ElMessage.error('加载小说列表失败')
  } finally {
    loading.value = false
  }
}

/** 重置搜索 */
function resetSearch() {
  searchForm.keyword = ''
  searchForm.status = ''
  currentPage.value = 1
  loadNovels()
}

/** 显示章节列表 */
async function showChapters(novel: any) {
  currentNovel.value = novel
  showChapterDrawer.value = true
  chaptersLoading.value = true
  try {
    const res = await getNovelChapters(novel.id) as any
    const data = res?.data || res
    chapters.value = data?.items || data?.data || data?.results || (Array.isArray(data) ? data : [])
  } catch {
    chapters.value = []
  } finally {
    chaptersLoading.value = false
  }
}

/** 显示人物列表 */
async function showCharacters(novel: any) {
  currentNovel.value = novel
  showCharacterDrawer.value = true
  charactersLoading.value = true
  try {
    const res = await getNovelCharacters(novel.id) as any
    const data = res?.data || res
    characters.value = data?.items || data?.data || data?.results || (Array.isArray(data) ? data : [])
  } catch {
    characters.value = []
  } finally {
    charactersLoading.value = false
  }
}

/** 删除小说 */
async function handleDelete(novel: any) {
  try {
    await ElMessageBox.confirm('确定删除该小说？删除后不可恢复', '确认删除', { type: 'warning' })
    await deleteNovel(novel.id)
    ElMessage.success('删除成功')
    loadNovels()
  } catch {
    // 用户取消或删除失败
  }
}

onMounted(() => {
  loadNovels()
})
</script>
