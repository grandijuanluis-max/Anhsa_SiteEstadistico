import axios from 'axios';

const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';

export interface BIRequestPayload {
    anio: number[];
    mes: number[];
    cliente?: string[];
    proveedor?: string[];
    rubro?: string[];
    subrubro?: string[];
    producto?: string[];
    vendedor?: string[];
    canal?: string[];
    search?: string;
}

export const biService = {
    getHealth: async () => {
        const res = await axios.get(`${API_BASE}/health`);
        return res.data;
    },

    getSummary: async (module: string, filters: BIRequestPayload) => {
        const res = await axios.post(`${API_BASE}/api/v1/${module}/summary`, filters);
        return res.data;
    },

    getSeries: async (module: string, filters: BIRequestPayload) => {
        const res = await axios.post(`${API_BASE}/api/v1/${module}/series`, filters);
        return res.data;
    },

    getRanking: async (module: string, type: string, filters: BIRequestPayload, measure: string = 'monto_neto', ascending: boolean = false) => {
        const res = await axios.post(`${API_BASE}/api/v1/${module}/ranking/${type}?measure=${measure}&ascending=${ascending}`, filters);
        return res.data;
    },

    getOperative: async (module: string, filters: BIRequestPayload) => {
        const res = await axios.post(`${API_BASE}/api/v1/${module}/operative`, filters);
        return res.data;
    },

    getAvailableFilters: async () => {
        const res = await axios.get(`${API_BASE}/api/v1/system/filters`);
        return res.data;
    }
};
