<template>
  <div class="tags-view-container">
    <div
      v-for="tag in visitedViews"
      :key="tag.path"
      class="tags-view-item"
      :class="{ active: isActive(tag) }"
      @click="goToTag(tag)"
      @contextmenu.prevent="openMenu(tag, $event)"
    >
      {{ tag.title }}
      <el-icon
        v-if="!isAffix(tag)"
        class="tag-close"
        :size="12"
        @click.stop="closeTag(tag)"
      >
        <Close />
      </el-icon>
    </div>

    <!-- 右键菜单 -->
    <ul v-show="contextMenu.visible" class="contextmenu" :style="contextMenuStyle">
      <li @click="closeCurrentTag">关闭当前</li>
      <li @click="closeOtherTags">关闭其他</li>
      <li @click="closeAllTags">关闭所有</li>
    </ul>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch, reactive, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import type { RouteLocationNormalized } from 'vue-router'

interface TagView {
  path: string
  title: string
  name: string
  affix?: boolean
  fullPath?: string
}

const route = useRoute()
const router = useRouter()

const visitedViews = ref<TagView[]>([])

/** 右键菜单状态 */
const contextMenu = reactive({
  visible: false,
  tag: null as TagView | null,
  x: 0,
  y: 0
})

/** 右键菜单样式 */
const contextMenuStyle = computed(() => ({
  left: contextMenu.x + 'px',
  top: contextMenu.y + 'px'
}))

/** 判断是否为当前激活标签 */
function isActive(tag: TagView): boolean {
  return tag.path === route.path
}

/** 判断是否为固定标签（不可关闭） */
function isAffix(tag: TagView): boolean {
  return tag.affix === true
}

/** 初始化固定标签（仪表盘始终显示） */
function initAffixTags() {
  addView({
    path: '/dashboard',
    title: '仪表盘',
    name: 'Dashboard',
    affix: true
  })
}

/** 添加标签 */
function addView(view: TagView) {
  if (visitedViews.value.some((v) => v.path === view.path)) return
  visitedViews.value.push(view)
}

/** 跳转到标签 */
function goToTag(tag: TagView) {
  router.push(tag.path)
}

/** 关闭标签 */
function closeTag(tag: TagView) {
  const index = visitedViews.value.findIndex((v) => v.path === tag.path)
  if (index === -1) return

  visitedViews.value.splice(index, 1)

  // 如果关闭的是当前标签，跳转到最后一个标签
  if (isActive(tag) && visitedViews.value.length > 0) {
    const lastTag = visitedViews.value[visitedViews.value.length - 1]
    router.push(lastTag.path)
  }
}

/** 关闭当前标签 */
function closeCurrentTag() {
  if (contextMenu.tag) {
    closeTag(contextMenu.tag)
  }
  contextMenu.visible = false
}

/** 关闭其他标签 */
function closeOtherTags() {
  if (contextMenu.tag) {
    visitedViews.value = visitedViews.value.filter(
      (v) => v.affix || v.path === contextMenu.tag!.path
    )
    if (!isActive(contextMenu.tag)) {
      router.push(contextMenu.tag.path)
    }
  }
  contextMenu.visible = false
}

/** 关闭所有标签 */
function closeAllTags() {
  visitedViews.value = visitedViews.value.filter((v) => v.affix)
  if (visitedViews.value.length > 0) {
    router.push(visitedViews.value[0].path)
  }
  contextMenu.visible = false
}

/** 打开右键菜单 */
function openMenu(tag: TagView, e: MouseEvent) {
  contextMenu.tag = tag
  contextMenu.x = e.clientX
  contextMenu.y = e.clientY
  contextMenu.visible = true
}

/** 监听路由变化，自动添加标签 */
watch(
  () => route.path,
  () => {
    if (route.meta?.title && !route.meta?.hidden) {
      addView({
        path: route.path,
        title: route.meta.title as string,
        name: route.name as string,
        affix: route.meta?.affix as boolean
      })
    }
  },
  { immediate: true }
)

/** 点击其他区域关闭右键菜单 */
function closeContextMenu() {
  contextMenu.visible = false
}
document.addEventListener('click', closeContextMenu)

/** 组件卸载时清理事件监听器 */
onUnmounted(() => {
  document.removeEventListener('click', closeContextMenu)
})

// 初始化
initAffixTags()
</script>

<style lang="scss" scoped>
.tags-view-container {
  height: var(--tags-height);
  background-color: var(--card-bg);
  border-bottom: 1px solid var(--border-color-light);
  display: flex;
  align-items: center;
  padding: 0 8px;
  flex-shrink: 0;
  overflow-x: auto;
  overflow-y: hidden;
  position: relative;

  &::-webkit-scrollbar {
    height: 0;
  }
}

.tags-view-item {
  display: inline-flex;
  align-items: center;
  height: 26px;
  padding: 0 10px;
  margin-right: 4px;
  font-size: 12px;
  border: 1px solid var(--border-color);
  border-radius: 3px;
  cursor: pointer;
  white-space: nowrap;
  transition: all 0.2s;
  color: var(--text-regular);
  background-color: var(--card-bg);
  flex-shrink: 0;

  &:hover {
    color: var(--primary-color);
  }

  &.active {
    color: var(--text-on-primary);
    background-color: var(--primary-color);
    border-color: var(--primary-color);
  }

  .tag-close {
    margin-left: 4px;
    border-radius: 50%;

    &:hover {
      background-color: var(--tag-close-hover-bg);
    }
  }
}

.contextmenu {
  position: fixed;
  z-index: 3000;
  list-style: none;
  padding: 5px 0;
  margin: 0;
  background-color: var(--card-bg);
  border-radius: 4px;
  box-shadow: var(--contextmenu-shadow);

  li {
    padding: 7px 16px;
    margin: 0;
    font-size: 13px;
    color: var(--text-regular);
    cursor: pointer;

    &:hover {
      background-color: var(--main-bg);
      color: var(--primary-color);
    }
  }
}
</style>
