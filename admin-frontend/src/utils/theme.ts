/**
 * 主题工具
 *
 * ECharts 画布渲染无法直接使用 CSS 变量，这里统一从根元素读取变量值，
 * 并在暗色/亮色切换时通知调用方重绘。
 */

/** 读取根元素上的 CSS 变量 */
export function cssVar(name: string, fallback = ''): string {
  if (typeof window === 'undefined' || typeof document === 'undefined') return fallback
  const value = getComputedStyle(document.documentElement).getPropertyValue(name)
  return value && value.trim() ? value.trim() : fallback
}

/**
 * 监听 html 根元素的 class 变化（暗色模式切换）
 * @param cb 主题变化回调
 * @returns 取消监听的函数
 */
export function watchThemeChange(cb: () => void): () => void {
  if (typeof MutationObserver === 'undefined') return () => {}
  const observer = new MutationObserver(() => cb())
  observer.observe(document.documentElement, { attributes: true, attributeFilter: ['class'] })
  return () => observer.disconnect()
}
