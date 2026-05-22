import { create } from 'zustand'
import client from '../api/client'

interface User {
  id: number
  email: string
  full_name: string
  role: string
  organization?: string
  license_number?: string
  is_active: boolean
  created_at: string
}

interface AuthState {
  user: User | null
  token: string | null
  login: (email: string, password: string) => Promise<void>
  logout: () => void
  loadUser: () => void
}

export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  token: localStorage.getItem('dm_token'),

  login: async (email: string, password: string) => {
    const resp = await client.post('/auth/login', { email, password })
    const { access_token, user } = resp.data
    localStorage.setItem('dm_token', access_token)
    set({ token: access_token, user })
  },

  logout: () => {
    localStorage.removeItem('dm_token')
    set({ token: null, user: null })
    window.location.href = '/login'
  },

  loadUser: () => {
    const token = localStorage.getItem('dm_token')
    if (token) {
      set({ token })
    }
  },
}))
