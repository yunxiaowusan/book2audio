<template>
  <div class="sidebar-container" :class="{ 'is-collapsed': collapsed }">
    <!-- Logo -->
    <div class="sidebar-logo">
      <el-icon :size="24" color="#409eff"><Reading /></el-icon>
      <span v-show="!collapsed" class="logo-text">小说朗读管理</span>
    </div>

    <!-- 菜单 -->
    <el-scrollbar>
      <el-menu
        :default-active="activeMenu"
        :collapse="collapsed"
        :collapse-transition="false"
        background-color="#304156"
        text-color="#bfcbd9"
        active-text-color="#409eff"
        router
      >
        <template v-for="group in menuRoutes" :key="group.path">
          <!-- 无子菜单（如仪表盘） -->
          <template v-if="!group.children || group.children.length === 0">
            <el-menu-item :index="group.path">
              <el-icon v-if="group.meta?.icon"><component :is="group.meta.icon" /></el-icon>
              <template #title>{{ group.meta?.title }}</template>
            </el-menu-item>
          </template>

          <!-- 多个子菜单 -->
          <el-sub-menu v-else :index="group.path">
            <template #title>
              <el-icon v-if="group.meta?.icon"><component :is="group.meta.icon" /></el-icon>
              <span>{{ group.meta?.title }}</span>
            </template>

            <el-menu-item
              v-for="child in group.children"
              :key="child.path"
              :index="child.path"
            >
              <el-icon v-if="child.meta?.icon"><component :is="child.meta.icon" /></el-icon>
              <template #title>{{ child.meta?.title }}</template>
            </el-menu-item>
          </el-sub-menu>
        </template>
      </el-menu>
    </el-scrollbar>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { menuGroups } from '@/router'
import { isRouteAllowed } from '@/router/permission'

defineProps<{
  collapsed: boolean
}>()

const route = useRoute()

/** 当前激活的菜单路径 */
const activeMenu = computed(() => route.path)

/**
 * 菜单分组
 *
 * - 过滤 hidden
 * - 按当前用户可见路由过滤（权限信息未知时后端放行全部，仅越权接口会 403）
 */
const menuRoutes = computed(() => {
  return menuGroups
    .filter((r) => !r.meta?.hidden)
    .map((r) => ({
      ...r,
      children: r.children.filter((c) => !c.meta?.hidden && isRouteAllowed(c.path))
    }))
    .filter((r) => (r.children.length > 0 ? true : isRouteAllowed(r.path)))
})
</script>

<style lang="scss" scoped>
.sidebar-container {
  width: var(--sidebar-width);
  height: 100vh;
  background-color: var(--sidebar-bg);
  transition: width 0.28s ease;
  overflow: hidden;
  flex-shrink: 0;

  &.is-collapsed {
    width: var(--sidebar-collapsed-width);
  }
}

.sidebar-logo {
  height: 50px;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 0 16px;
  background-color: var(--sidebar-logo-bg);
  overflow: hidden;

  .logo-text {
    color: var(--sidebar-logo-text);
    font-size: 16px;
    font-weight: 600;
    white-space: nowrap;
    margin-left: 8px;
  }
}

.el-scrollbar {
  height: calc(100vh - 50px);
}

.el-menu {
  border-right: none;

  // 折叠状态下的样式
  &.el-menu--collapse {
    :deep(.el-sub-menu__title span),
    :deep(.el-sub-menu__title .el-sub-menu__icon-arrow) {
      display: none;
    }
  }
}
</style>
