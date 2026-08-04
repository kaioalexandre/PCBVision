import { create } from 'zustand'
import { api } from '../services/api'

interface AppStore {
  token: string | null
  user: any | null
  isAuthenticated: boolean
  login: (email: string, password: string) => Promise<void>
  logout: () => void
  loadUser: () => Promise<void>
}

export const useAppStore = create<AppStore>((set) => ({
  token: localStorage.getItem('token'),
  user: null,
  isAuthenticated: !!localStorage.getItem('token'),

  login: async (email, password) => {
    const { access_token } = await api.login(email, password)
    localStorage.setItem('token', access_token)
    set({ token: access_token, isAuthenticated: true })
    const user = await api.getMe()
    set({ user })
  },

  logout: () => {
    localStorage.removeItem('token')
    set({ token: null, user: null, isAuthenticated: false })
  },

  loadUser: async () => {
    try {
      const user = await api.getMe()
      set({ user, isAuthenticated: true })
    } catch {
      set({ token: null, user: null, isAuthenticated: false })
      localStorage.removeItem('token')
    }
  },
}))
