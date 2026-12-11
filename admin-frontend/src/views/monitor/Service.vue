<template>
  <div class="page-container">
    <div class="page-header">
      <span class="page-title">服务状态</span>
      <el-button type="primary" @click="loadServices">
        <el-icon><Refresh /></el-icon>刷新
      </el-button>
    </div>

    <el-row :gutter="16">
      <!-- Django 管理后台 -->
      <el-col :span="12">
        <el-card shadow="hover" class="service-card">
          <div class="service-header">
            <div class="service-icon" :class="getServiceClass(django.status)">
              <el-icon :size="32"><Connection /></el-icon>
            </div>
            <div class="service-info">
              <h3>Django 管理后台</h3>
              <el-tag :type="django.status === 'running' ? 'success' : 'danger'" size="small">
                {{ getStatusText(django.status) }}
              </el-tag>
            </div>
          </div>
          <el-descriptions :column="1" border size="small" style="margin-top: 16px">
            <el-descriptions-item label="服务名称">{{ django.name || '-' }}</el-descriptions-item>
            <el-descriptions-item label="访问地址">{{ django.host || '-' }}</el-descriptions-item>
          </el-descriptions>
        </el-card>
      </el-col>

      <!-- FastAPI 服务 -->
      <el-col :span="12">
        <el-card shadow="hover" class="service-card">
          <div class="service-header">
            <div class="service-icon" :class="getServiceClass(fastapi.status)">
              <el-icon :size="32"><Cpu /></el-icon>
            </div>
            <div class="service-info">
              <h3>FastAPI 业务服务</h3>
              <el-tag :type="fastapi.status === 'running' ? 'success' : 'danger'" size="small">
                {{ getStatusText(fastapi.status) }}
              </el-tag>
            </div>
          </div>
          <el-descriptions :column="1" border size="small" style="margin-top: 16px">
            <el-descriptions-item label="服务名称">{{ fastapi.name || '-' }}</el-descriptions-item>
            <el-descriptions-item label="访问地址">{{ fastapi.url || '-' }}</el-descriptions-item>
          </el-descriptions>
        </el-card>
      </el-col>
    </el-row>

    <el-row :gutter="16" style="margin-top: 16px">
      <!-- Redis 状态 -->
      <el-col :span="12">
        <el-card shadow="hover" class="service-card">
          <div class="service-header">
            <div class="service-icon" :class="getServiceClass(redis.status)">
              <el-icon :size="32"><Coin /></el-icon>
            </div>
            <div class="service-info">
              <h3>Redis 缓存</h3>
              <el-tag :type="redis.status === 'running' ? 'success' : 'danger'" size="small">
                {{ getStatusText(redis.status) }}
              </el-tag>
            </div>
          </div>
          <el-descriptions :column="1" border size="small" style="margin-top: 16px">
            <el-descriptions-item label="服务名称">{{ redis.name || '-' }}</el-descriptions-item>
            <el-descriptions-item label="状态详情">{{ redis.detail || '-' }}</el-descriptions-item>
          </el-descriptions>
        </el-card>
      </el-col>

      <!-- 数据库状态 -->
      <el-col :span="12">
        <el-card shadow="hover" class="service-card">
          <div class="service-header">
            <div class="service-icon" :class="getServiceClass(database.status)">
              <el-icon :size="32"><Coin /></el-icon>
            </div>
            <div class="service-info">
              <h3>数据库</h3>
              <el-tag :type="database.status === 'running' ? 'success' : 'danger'" size="small">
                {{ getStatusText(database.status) }}
              </el-tag>
            </div>
          </div>
          <el-descriptions :column="1" border size="small" style="margin-top: 16px">
            <el-descriptions-item label="服务名称">{{ database.name || '-' }}</el-descriptions-item>
            <el-descriptions-item label="状态详情">{{ database.detail || '-' }}</el-descriptions-item>
          </el-descriptions>
        </el-card>
      </el-col>
    </el-row>

    <!-- 数据库统计 -->
    <el-row :gutter="16" style="margin-top: 16px">
      <el-col :span="24">
        <el-card shadow="hover">
          <template #header><span>数据库统计</span></template>
          <el-descriptions :column="4" border>
            <el-descriptions-item label="用户数">{{ databaseStats.users ?? '-' }}</el-descriptions-item>
            <el-descriptions-item label="小说数">{{ databaseStats.novels ?? '-' }}</el-descriptions-item>
            <el-descriptions-item label="章节数">{{ databaseStats.chapters ?? '-' }}</el-descriptions-item>
            <el-descriptions-item label="订单数">{{ databaseStats.orders ?? '-' }}</el-descriptions-item>
          </el-descriptions>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, onActivated } from 'vue'
import { getServiceStatus } from '@/api/monitor'

defineOptions({ name: 'MonitorService' })

const django = ref<Record<string, any>>({ status: 'unknown' })
const fastapi = ref<Record<string, any>>({ status: 'unknown' })
const redis = ref<Record<string, any>>({ status: 'unknown' })
const database = ref<Record<string, any>>({ status: 'unknown' })
const databaseStats = ref<Record<string, any>>({})

/** 获取服务状态样式类 */
function getServiceClass(status: string): string {
  switch (status) {
    case 'running': return 'status-running'
    case 'offline':
    case 'error':
    case 'stopped': return 'status-stopped'
    default: return 'status-unknown'
  }
}

/** 获取状态文本 */
function getStatusText(status: string): string {
  switch (status) {
    case 'running': return '运行中'
    case 'offline': return '离线'
    case 'error': return '错误'
    case 'stopped': return '已停止'
    default: return '未知'
  }
}

/** 加载服务状态 */
async function loadServices() {
  try {
    const res = await getServiceStatus() as any
    const data = res?.data || res || {}
    django.value = data.django_admin || { status: 'unknown' }
    fastapi.value = data.fastapi || { status: 'unknown' }
    redis.value = data.redis || { status: 'unknown' }
    database.value = data.database || { status: 'unknown' }
    databaseStats.value = data.database_stats || {}
  } catch {
    // 使用默认值
  }
}

onMounted(() => {
  loadServices()
})

// keep-alive：回到页面时刷新服务状态
onActivated(() => {
  loadServices()
})
</script>

<style lang="scss" scoped>
.service-card {
  height: 100%;
}

.service-header {
  display: flex;
  align-items: center;
  gap: 16px;
}

.service-icon {
  width: 56px;
  height: 56px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--text-on-primary);
  flex-shrink: 0;

  &.status-running {
    background: linear-gradient(135deg, #67c23a, #95d475);
  }

  &.status-stopped {
    background: linear-gradient(135deg, #f56c6c, #f89898);
  }

  &.status-unknown {
    background: var(--info-color);
  }
}

.service-info {
  h3 {
    margin: 0 0 4px;
    font-size: 16px;
    font-weight: 600;
    color: var(--text-primary);
  }
}
</style>
