export function formatDate(value: string): string {
  return new Intl.DateTimeFormat('en-IN', {
    timeZone: 'Asia/Kolkata',
    year: 'numeric',
    month: 'short',
    day: '2-digit',
  }).format(new Date(value))
}

export function formatDateTime(value: string): string {
  return new Intl.DateTimeFormat('en-IN', {
    timeZone: 'Asia/Kolkata',
    year: 'numeric',
    month: 'short',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  }).format(new Date(value))
}

export function formatOverdueDuration(dueAt: string, nowMs = Date.now()): string {
  const dueMs = new Date(dueAt).getTime()
  if (Number.isNaN(dueMs)) return '-'
  const elapsedMs = nowMs - dueMs
  if (elapsedMs <= 0) return 'Due now'
  const totalHours = Math.floor(elapsedMs / 3_600_000)
  if (totalHours < 1) return 'Under 1 hour'
  if (totalHours < 24) return `${totalHours} ${totalHours === 1 ? 'hour' : 'hours'} overdue`
  const days = Math.floor(totalHours / 24)
  return `${days} ${days === 1 ? 'day' : 'days'} overdue`
}
