export function formatStatus(status: string): string {
  return status
    .toLowerCase()
    .split('_')
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(' ')
}

const ELIGIBILITY_EXPLANATIONS: Record<string, string> = {
  'member is suspended':
    'Account is suspended. Reactivate this member before reserving or checking out.',
  'outstanding balance exceeds 10000 paise':
    'Unpaid balance exceeds ₹100.00. Record a payment to reduce the balance to ₹100.00 or less.',
  'a loan is overdue by more than 14 days':
    'A checked-out loan is overdue by more than 14 days. Return the overdue equipment first.',
  'member has reached the maximum of 3 active loans':
    'Member already holds the maximum of 3 active loans (reserved or checked out).',
}

export function formatEligibilityReason(reason: string): string {
  const mapped = ELIGIBILITY_EXPLANATIONS[reason]
  if (mapped) return mapped
  return reason.charAt(0).toUpperCase() + reason.slice(1)
}
