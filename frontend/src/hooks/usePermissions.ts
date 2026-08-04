import { useAppStore } from '../stores/appStore'

export function usePermissions() {
  const user = useAppStore((s) => s.user)
  const isAdmin = user?.is_admin === true || user?.role_name === 'administrator'
  return { isAdmin, isOperator: !isAdmin, user }
}
