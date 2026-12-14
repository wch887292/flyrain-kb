/**
 * 时间显示工具
 *
 * 后端统一返回带时区的 ISO 8601 字符串（如 2026-10-07T22:23:48.439008-05:00），
 * 直接在模板里渲染会显示原始字符串，这里统一转成本地时区的可读格式。
 */

const pad = (n: number) => String(n).padStart(2, '0')

/** 格式化为「YYYY-MM-DD HH:mm」 */
export function formatDateTime(value?: string | null): string {
  if (!value) return '-'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return String(value)
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}`
}

/** 仅日期「YYYY-MM-DD」 */
export function formatDate(value?: string | null): string {
  if (!value) return '-'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return String(value)
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
}
