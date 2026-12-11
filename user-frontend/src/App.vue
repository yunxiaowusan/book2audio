<template>
  <el-config-provider :locale="zhCn">
    <router-view />
  </el-config-provider>
</template>

<script setup lang="ts">
// 使用带类型声明的语言包路径（dist 产物无类型声明）
import zhCn from 'element-plus/es/locale/lang/zh-cn'
import { onMounted } from 'vue'
import { useUserStore } from '@/store'

const userStore = useUserStore()

// 硬刷新后 Pinia 内存态会丢：只要本地还有 token 就重新拉取用户信息，
// 否则 Header 会一直显示「未登录」，而接口其实是有鉴权的
onMounted(() => {
  if (userStore.token) {
    void userStore.fetchUserInfo()
  }
})
</script>

<style lang="scss">
html, body {
  margin: 0;
  padding: 0;
  height: 100%;
  font-family: 'PingFang SC', 'Microsoft YaHei', sans-serif;
}

#app {
  height: 100%;
  color: var(--text-primary);
}
</style>
