import axios from 'axios'

const api = axios.create({
    baseURL: (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000') + '/api/v1',
})

export const biApi = {
    getSummary: async (filters: any) => {
        const res = await api.post('/analytics/summary', filters)
        return res.data
    },
    getSeries: async (measure: string, filters: any) => {
        const res = await api.post(`/analytics/series?measure=${measure}`, filters)
        return res.data
    },
    getRanking: async (dimension: string, filters: any) => {
        const res = await api.post(`/analytics/ranking/${dimension}`, filters)
        return res.data
    },
    getGrid: async (page: number, filters: any) => {
        const res = await api.post(`/analytics/grid?page=${page}`, filters)
        return res.data
    }
}
