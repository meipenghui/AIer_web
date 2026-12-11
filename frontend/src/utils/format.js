export function formatApprovalArgs(args) {
  if (args === undefined || args === null) return ''
  if (typeof args !== 'object') return String(args)
  try {
    return JSON.stringify(args, null, 2)
  } catch {
    return String(args)
  }
}

export function formatNumber(value) {
  const number = Number(value)
  return Number.isFinite(number) ? number.toLocaleString('zh-CN') : '-'
}

export function clampPercent(value) {
  const number = Number(value)
  if (!Number.isFinite(number)) return 0
  return Math.min(100, Math.max(0, number))
}
