<template>
  <footer class="app-footer">
    <div class="footer-content">
      <p>&copy; {{ currentYear }} 小说朗读 - 智能语音合成平台</p>
    </div>
  </footer>
</template>

<script setup lang="ts">
const currentYear = new Date().getFullYear()
</script>

<style lang="scss" scoped>
.app-footer {
  background: var(--bg-card);
  color: var(--text-secondary);
  padding: 24px;
  text-align: center;
  border-top: 1px solid var(--border-light);
  transition: background-color 0.3s, color 0.3s;
}

.footer-content {
  max-width: 1200px;
  margin: 0 auto;

  p {
    margin: 0;
    font-size: 14px;
    opacity: 0.8;
  }
}
</style>
