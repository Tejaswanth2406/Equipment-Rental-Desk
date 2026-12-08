export function formatCurrency(paise: number): string {
  if (!Number.isSafeInteger(paise)) throw new RangeError('Paise must be a safe integer.')
  const negative = paise < 0
  const absolutePaise = BigInt(negative ? -paise : paise)
  const rupees = absolutePaise / 100n
  const remainder = absolutePaise % 100n
  const formattedRupees = new Intl.NumberFormat('en-IN', {
    maximumFractionDigits: 0,
  }).format(rupees)
  return `${negative ? '-' : ''}₹${formattedRupees}.${String(remainder).padStart(2, '0')}`
}

export function rupeesToPaise(value: string): number | null {
  const trimmed = value.trim()
  if (!trimmed) return null
  if (!/^(?:0|[1-9]\d*)(?:\.\d{1,2})?$/.test(trimmed)) return null
  const [rupees, fraction = ''] = trimmed.split('.')
  const paise = BigInt(rupees) * 100n + BigInt(fraction.padEnd(2, '0'))
  return paise <= BigInt(Number.MAX_SAFE_INTEGER) ? Number(paise) : null
}

export function paiseToRupees(paise: number): string | null {
  if (!Number.isSafeInteger(paise) || paise < 0) return null
  const integerPaise = BigInt(paise)
  const rupees = integerPaise / 100n
  const remainder = integerPaise % 100n
  return `${rupees}.${String(remainder).padStart(2, '0')}`
}
