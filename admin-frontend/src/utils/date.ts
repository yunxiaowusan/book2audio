/**
 * 日期工具
 */

/**
 * 将 Date 格式化为本地时区的 YYYY-MM-DD
 *
 * 不要用 toISOString()：它会先转成 UTC，中国时区（UTC+8）的本地零点
 * 会被算成前一天，导致按日期筛选时区间整体前移一天。
 */
export function formatLocalDate(date: Date): string {
  if (!date || Number.isNaN(date.getTime())) return ''
  const y = date.getFullYear()
  const m = String(date.getMonth() + 1).padStart(2, '0')
  const d = String(date.getDate()).padStart(2, '0')
  return `${y}-${m}-${d}`
}
