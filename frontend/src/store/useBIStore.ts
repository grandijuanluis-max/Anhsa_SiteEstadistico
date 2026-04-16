import { create } from 'zustand'

interface StandardFilters {
    anio: number[];
    mes: number[];
    cliente: string[];
    proveedor: string[];
    rubro: string[];
    subrubro: string[];
    producto: string[];
    vendedor: string[];
    canal: string[];
    search?: string;
}

interface BIState {
    filters: StandardFilters;
    activeTab: 'executive' | 'analytical' | 'operative' | 'dynamic';
    activeModule: 'sales' | 'purchases' | 'selector';
    loading: boolean;
    setFilter: (key: keyof StandardFilters, value: any) => void;
    setTab: (tab: 'executive' | 'analytical' | 'operative' | 'dynamic') => void;
    setModule: (module: 'sales' | 'purchases' | 'selector') => void;
    setLoading: (loading: boolean) => void;
    resetFilters: () => void;
}

export const useBIStore = create<BIState>((set) => ({
    filters: {
        anio: [new Date().getFullYear()],
        mes: [],
        cliente: [],
        proveedor: [],
        rubro: [],
        subrubro: [],
        producto: [],
        vendedor: [],
        canal: [],
    },
    activeTab: 'executive',
    activeModule: 'selector',
    loading: false,
    setFilter: (key, value) => set((state) => ({
        filters: {
            ...state.filters,
            [key]: value
        }
    })),
    setTab: (tab) => set({ activeTab: tab }),
    setModule: (module) => set({ activeModule: module }),
    setLoading: (loading) => set({ loading }),
    resetFilters: () => set({
        filters: {
            anio: [new Date().getFullYear()],
            mes: [],
            cliente: [],
            proveedor: [],
            rubro: [],
            subrubro: [],
            producto: [],
            vendedor: [],
            canal: [],
        }
    }),
}))
