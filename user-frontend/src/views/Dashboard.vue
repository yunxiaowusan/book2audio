<template>
  <div class="dashboard-page">
    <Header />

    <div class="dashboard-content">
      <!-- 用户信息卡片 -->
      <el-card class="user-card" shadow="hover">
        <div class="user-info">
          <el-avatar :size="80" :src="avatarUrl">
            {{ userStore.userInfo?.username?.charAt(0) }}
          </el-avatar>
          <div class="user-detail">
            <h2>{{ userStore.userInfo?.username }}</h2>
            <p class="user-id">ID: {{ userStore.userInfo?.id }}</p>
            <div class="user-tags">
              <el-tag v-if="userStore.userInfo?.identity === 2" type="success" size="small">普通用户</el-tag>
              <el-tag v-else type="info" size="small">管理员</el-tag>
            </div>
          </div>
          <div class="user-balance">
            <span class="balance-label">账户余额</span>
            <span class="balance-value">¥{{ userStore.balance.toFixed(2) }}</span>
            <el-button type="primary" size="small" @click="$router.push('/recharge')">充值</el-button>
          </div>
        </div>
      </el-card>

      <!-- 快捷操作 -->
      <div class="quick-actions">
        <el-card v-for="action in quickActions" :key="action.title" shadow="hover" class="action-card"
          @click="$router.push(action.path)">
          <el-icon :size="32" :color="action.color">
            <component :is="action.icon" />
          </el-icon>
          <span>{{ action.title }}</span>
        </el-card>
      </div>

      <!-- 最近小说 -->
      <el-card class="recent-novels" shadow="hover">
        <template #header>
          <div class="card-header">
            <span>最近小说</span>
            <el-button text @click="$router.push('/novels')">查看全部</el-button>
          </div>
        </template>

        <el-table v-loading="loading" :data="recentNovels" style="width: 100%">
          <el-table-column prop="title" label="书名" min-width="200" />
          <el-table-column prop="chapter_count" label="章节数" width="100" align="center" />
          <el-table-column prop="status" label="状态" width="120" align="center">
            <template #default="{ row }">
              <el-tag :type="getStatusType(row.status)">{{ getStatusText(row.status) }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="create_datetime" label="上传时间" width="180" />
          <el-table-column label="操作" width="180" align="center">
            <template #default="{ row }">
              <el-button text type="primary" @click="$router.push(`/synthesis/${row.id}`)">合成</el-button>
              <el-button text type="danger" @click="handleDelete(row)">删除</el-button>
            </template>
          </el-table-column>

          <template #empty>
            <el-empty v-if="loadError" description="加载失败，请重试" :image-size="80">
              <el-button type="primary" :loading="loading" @click="loadNovels">重试</el-button>
            </el-empty>
            <el-empty v-else description="还没有小说，上传一本开始创作吧" :image-size="80">
              <el-button type="primary" @click="$router.push('/upload')">上传小说</el-button>
            </el-empty>
          </template>
        </el-table>
      </el-card>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessageBox, ElMessage } from 'element-plus'
import { useUserStore } from '@/store'
import Header from '@/components/Header.vue'
import { getNovelList, deleteNovel } from '@/api/novel'
import { useAvatarUrl } from '@/composables/useAvatarUrl'
import { isHandledError } from '@/api/request'

const router = useRouter()
const userStore = useUserStore()
/** 头像地址（需鉴权加载，失败时为空字符串，回退到首字母） */
const avatarUrl = useAvatarUrl(() => userStore.userInfo?.avatar)

const recentNovels = ref<Record<string, unknown>[]>([])
const loading = ref(false)
const loadError = ref(false)

/**
 * 兼容响应拦截器「已解包」与「未解包」两种形态，提取业务数据
 * （request 拦截器已返回 response.data，若后端再包一层 data 也能正确取出）
 */
function unwrapData<T>(res: unknown): T {
  if (res && typeof res === 'object' && !Array.isArray(res)) {
    const payload = (res as { data?: unknown }).data
    if (payload !== undefined) return payload as T
  }
  return res as T
}

const quickActions = [
  { icon: 'Upload', title: '上传小说', path: '/upload', color: 'var(--el-color-primary)' },
  { icon: 'Collection', title: '我的小说', path: '/novels', color: 'var(--el-color-success)' },
  { icon: 'Microphone', title: '音色管理', path: '/voices', color: 'var(--el-color-primary)' },
  { icon: 'Wallet', title: '充值中心', path: '/recharge', color: 'var(--el-color-warning)' },
  { icon: 'Document', title: '订单记录', path: '/orders', color: 'var(--el-color-danger)' },
  { icon: 'User', title: '个人设置', path: '/profile', color: 'var(--el-color-info)' },
]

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

/** 加载小说列表 */
async function loadNovels() {
  loading.value = true
  loadError.value = false
  try {
    const res = await getNovelList()
    const list = unwrapData<Record<string, unknown>[]>(res)
    recentNovels.value = Array.isArray(list) ? list.slice(0, 5) : []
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

onMounted(() => {
  userStore.fetchUserInfo()
  loadNovels()
})
</script>

<style lang="scss" scoped>
.dashboard-page {
  min-height: 100vh;
  background: var(--bg-color, #f5f7fa);
  transition: background-color 0.3s;
}

.dashboard-content {
  max-width: 1200px;
  margin: 0 auto;
  padding: 24px;
}

.user-card {
  margin-bottom: 24px;
}

.user-info {
  display: flex;
  align-items: center;
  gap: 24px;
}

.user-detail {
  flex: 1;

  h2 {
    margin: 0 0 4px;
    font-size: 20px;
    color: var(--text-primary, #333);
  }

  .user-id {
    color: var(--text-secondary, #999);
    font-size: 14px;
    margin: 0 0 8px;
  }
}

.user-balance {
  text-align: right;

  .balance-label {
    display: block;
    color: var(--text-secondary, #999);
    font-size: 14px;
    margin-bottom: 4px;
  }

  .balance-value {
    display: block;
    font-size: 28px;
    font-weight: 600;
    color: var(--el-color-warning);
    margin-bottom: 8px;
  }
}

.quick-actions {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
  gap: 16px;
  margin-bottom: 24px;
}

.action-card {
  cursor: pointer;
  text-align: center;
  transition: transform 0.3s;

  &:hover {
    transform: translateY(-4px);
  }

  :deep(.el-card__body) {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 8px;
    padding: 24px;
  }

  span {
    color: var(--text-primary, #333);
  }
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
</style>
