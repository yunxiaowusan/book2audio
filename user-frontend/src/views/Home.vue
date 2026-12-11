<template>
  <div class="home-page">
    <!-- 顶部导航 -->
    <header class="home-header">
      <div class="header-content">
        <div class="logo">
          <el-icon :size="32"><Microphone /></el-icon>
          <span class="logo-text">小说朗读</span>
        </div>
        <nav class="nav-actions">
          <!-- 暗色模式切换 -->
          <el-tooltip :content="isDark ? '切换亮色模式' : '切换暗色模式'" placement="bottom">
            <el-icon class="theme-toggle" @click="toggleTheme">
              <Moon v-if="!isDark" />
              <Sunny v-else />
            </el-icon>
          </el-tooltip>

          <template v-if="userStore.isLoggedIn">
            <el-button text @click="$router.push('/dashboard')">用户中心</el-button>
            <el-button text @click="$router.push('/novels')">我的小说</el-button>
          </template>
          <template v-else>
            <el-button @click="$router.push('/login')">登录</el-button>
            <el-button type="primary" @click="$router.push('/register')">免费注册</el-button>
          </template>
        </nav>
      </div>
    </header>

    <!-- 主视觉区域 -->
    <section class="hero-section">
      <div class="hero-content">
        <h1 class="hero-title">
          AI 驱动的<br />
          <span class="gradient-text">智能小说朗读</span>
        </h1>
        <p class="hero-desc">
          基于先进的 AI 语音合成技术，为每个角色赋予独特的声音。
          上传您的小说，一键生成专业级有声书。
        </p>
        <div class="hero-actions">
          <el-button type="primary" size="large" @click="$router.push(userStore.isLoggedIn ? '/upload' : '/register')">
            立即体验
          </el-button>
          <el-button size="large" plain @click="scrollToFeatures">
            了解更多
          </el-button>
        </div>
      </div>
      <div class="hero-visual">
        <div class="wave-animation">
          <div v-for="i in 5" :key="i" class="wave-bar" :style="{ animationDelay: `${i * 0.1}s` }" />
        </div>
      </div>
    </section>

    <!-- 功能特性 -->
    <section ref="featuresRef" class="features-section">
      <h2 class="section-title">核心功能</h2>
      <div class="features-grid">
        <div v-for="feature in features" :key="feature.title" class="feature-card">
          <el-icon :size="48" :color="feature.color">
            <component :is="feature.icon" />
          </el-icon>
          <h3>{{ feature.title }}</h3>
          <p>{{ feature.desc }}</p>
        </div>
      </div>
    </section>

    <!-- 使用流程 -->
    <section class="steps-section">
      <h2 class="section-title">三步生成有声书</h2>
      <div class="steps-grid">
        <div v-for="(step, index) in steps" :key="index" class="step-card">
          <div class="step-number">{{ index + 1 }}</div>
          <h3>{{ step.title }}</h3>
          <p>{{ step.desc }}</p>
        </div>
      </div>
    </section>

    <!-- 底部 -->
    <footer class="home-footer">
      <p>&copy; 2026 小说朗读 - 智能语音合成平台</p>
    </footer>
  </div>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { useUserStore, useThemeStore } from '@/store'

const userStore = useUserStore()
const themeStore = useThemeStore()
const featuresRef = ref<HTMLElement>()

const isDark = computed(() => themeStore.isDark)

/** 切换主题 */
function toggleTheme() {
  themeStore.toggleTheme()
}

/** 滚动到功能区域 */
function scrollToFeatures() {
  featuresRef.value?.scrollIntoView({ behavior: 'smooth' })
}

/** 功能特性列表 */
const features = [
  { icon: 'MagicStick', title: 'AI 智能分析', desc: '自动识别小说角色，智能分配音色，无需手动配置', color: 'var(--el-color-primary)' },
  { icon: 'Microphone', title: '多角色配音', desc: '为每个角色生成独特声音，对话与旁白自动区分', color: 'var(--el-color-success)' },
  { icon: 'Headset', title: '极致克隆', desc: '596+ 精选音色库，支持自定义音色生成', color: 'var(--el-color-warning)' },
  { icon: 'VideoPlay', title: '一键合成', desc: '上传小说文件，自动化流水线处理，省时省力', color: 'var(--el-color-danger)' },
]

/** 使用流程 */
const steps = [
  { title: '上传小说', desc: '支持 TXT 格式，自动解析章节结构' },
  { title: 'AI 分析', desc: '自动识别角色并匹配最佳音色' },
  { title: '生成有声书', desc: '一键合成，下载完整音频文件' },
]
</script>

<style lang="scss" scoped>
.home-page {
  min-height: 100vh;
  background: var(--bg-color, #f5f7fa);
  transition: background-color 0.3s;

  // 顶部导航的半透明底色（随主题切换，避免硬编码白色）
  --header-bg: rgba(255, 255, 255, 0.95);
  --header-shadow: 0 1px 4px rgba(0, 0, 0, 0.08);
  --card-shadow: 0 12px 24px rgba(0, 0, 0, 0.1);
}

html.dark .home-page {
  --header-bg: rgba(29, 30, 31, 0.95);
  --header-shadow: 0 1px 4px rgba(0, 0, 0, 0.35);
  --card-shadow: 0 12px 24px rgba(0, 0, 0, 0.35);
}

.home-header {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  z-index: 100;
  background: var(--header-bg);
  backdrop-filter: blur(10px);
  box-shadow: var(--header-shadow);
  transition: background-color 0.3s;
}

.header-content {
  display: flex;
  align-items: center;
  justify-content: space-between;
  max-width: 1200px;
  margin: 0 auto;
  padding: 16px 24px;
}

.logo {
  display: flex;
  align-items: center;
  gap: 8px;
  color: var(--el-color-primary);
}

.logo-text {
  font-size: 20px;
  font-weight: 600;
}

.nav-actions {
  display: flex;
  align-items: center;
  gap: 12px;
}

.theme-toggle {
  font-size: 20px;
  cursor: pointer;
  padding: 4px;
  border-radius: 4px;
  color: var(--text-regular, #606266);
  transition: color 0.2s, background-color 0.2s;

  &:hover {
    color: var(--el-color-primary);
    background-color: var(--el-color-primary-light-9);
  }
}

.hero-section {
  display: flex;
  align-items: center;
  justify-content: space-between;
  max-width: 1200px;
  margin: 0 auto;
  padding: 120px 24px 80px;
  gap: 60px;
}

.hero-content {
  flex: 1;
}

.hero-title {
  font-size: 48px;
  font-weight: 700;
  line-height: 1.3;
  margin-bottom: 24px;
  color: var(--text-primary, #333);
}

.gradient-text {
  background: linear-gradient(135deg, var(--el-color-primary), var(--el-color-success));
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
}

.hero-desc {
  font-size: 18px;
  color: var(--text-regular, #666);
  line-height: 1.8;
  margin-bottom: 32px;
  max-width: 480px;
}

.hero-actions {
  display: flex;
  gap: 16px;
}

.hero-visual {
  flex-shrink: 0;
}

.wave-animation {
  display: flex;
  align-items: center;
  gap: 8px;
  height: 200px;
}

.wave-bar {
  width: 12px;
  background: linear-gradient(180deg, var(--el-color-primary), var(--el-color-success));
  border-radius: 6px;
  animation: wave 1.2s ease-in-out infinite;
}

@keyframes wave {
  0%, 100% { height: 40px; }
  50% { height: 160px; }
}

.features-section, .steps-section {
  max-width: 1200px;
  margin: 0 auto;
  padding: 80px 24px;
}

.section-title {
  text-align: center;
  font-size: 32px;
  font-weight: 600;
  margin-bottom: 48px;
  color: var(--text-primary, #333);
}

.features-grid, .steps-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  gap: 24px;
}

.feature-card, .step-card {
  background: var(--bg-card);
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 12px;
  padding: 32px;
  text-align: center;
  transition: transform 0.3s, box-shadow 0.3s, background-color 0.3s;

  &:hover {
    transform: translateY(-4px);
    box-shadow: var(--card-shadow);
  }

  h3 {
    margin: 16px 0 8px;
    font-size: 18px;
    color: var(--text-primary, #333);
  }

  p {
    color: var(--text-regular, #666);
    font-size: 14px;
    line-height: 1.6;
  }
}

.step-number {
  width: 48px;
  height: 48px;
  margin: 0 auto;
  background: linear-gradient(135deg, var(--el-color-primary), var(--el-color-success));
  color: var(--el-color-white);
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 24px;
  font-weight: 600;
}

.home-footer {
  text-align: center;
  padding: 32px;
  color: var(--text-secondary, #999);
  font-size: 14px;
}

@media (max-width: 768px) {
  .hero-section {
    flex-direction: column;
    padding: 100px 16px 60px;
  }

  .hero-title {
    font-size: 32px;
  }

  .hero-visual {
    display: none;
  }
}
</style>
