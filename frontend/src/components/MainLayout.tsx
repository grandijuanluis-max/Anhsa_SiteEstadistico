import React, { useState, useEffect } from 'react';
import { ArrowLeft } from 'lucide-react';
import { useBIStore } from '../store/useBIStore';
import { biService } from '../services/biService';
import MultiSelect from './MultiSelect';

const LOGO_URL = '/assets/logo.png';

// Standard 3.2: Filter mapping handled via backend analytics

const MONTH_OPTIONS = [
    { label: 'Enero', value: 1 },
    { label: 'Febrero', value: 2 },
    { label: 'Marzo', value: 3 },
    { label: 'Abril', value: 4 },
    { label: 'Mayo', value: 5 },
    { label: 'Junio', value: 6 },
    { label: 'Julio', value: 7 },
    { label: 'Agosto', value: 8 },
    { label: 'Septiembre', value: 9 },
    { label: 'Octubre', value: 10 },
    { label: 'Noviembre', value: 11 },
    { label: 'Diciembre', value: 12 },
];

interface MainLayoutProps {
    children: React.ReactNode;
}

const MainLayout: React.FC<MainLayoutProps> = ({ children }) => {
    const { filters, activeTab, loading, setTab, setFilter, setModule } = useBIStore();
    const [isOnline, setIsOnline] = useState(false);
    const [availableYears, setAvailableYears] = useState<any[]>([]);

    useEffect(() => {
        const checkStatus = async () => {
            try {
                const res = await biService.getHealth();
                setIsOnline(res.status === 'online');

                if (res.status === 'online') {
                    const filtersRes = await biService.getAvailableFilters();
                    setAvailableYears(filtersRes.anio || []);
                }
            } catch {
                setIsOnline(false);
            }
        };
        checkStatus();
        const interval = setInterval(checkStatus, 10000);
        return () => clearInterval(interval);
    }, []);

    return (
        <div className={`bi-app ${loading ? 'loading' : ''}`}>
            <header className="bi-header">
                <div className="brand" onClick={() => setModule('selector')} style={{ cursor: 'pointer' }}>
                    <img src={LOGO_URL} className="brand-logo" alt="AH Logo" />
                    <h1>Antonio Herrera <span className="highlight">BI</span></h1>
                </div>

                <nav className="bi-nav">
                    <span className={`nav-item ${activeTab === 'executive' ? 'active' : ''}`} onClick={() => setTab('executive')}>EJECUTIVA</span>
                    <span className={`nav-item ${activeTab === 'analytical' ? 'active' : ''}`} onClick={() => setTab('analytical')}>ANALÍTICA</span>
                    <span className={`nav-item ${activeTab === 'operative' ? 'active' : ''}`} onClick={() => setTab('operative')}>OPERATIVA</span>
                    <span className={`nav-item ${activeTab === 'dynamic' ? 'active' : ''}`} onClick={() => setTab('dynamic')}>DINÁMICA</span>
                </nav>

                <div className="system-status" style={{ display: 'flex', gap: '20px', alignItems: 'center' }}>
                    <div onClick={() => setModule('selector')} style={{ display: 'flex', alignItems: 'center', gap: '8px', cursor: 'pointer', color: 'var(--primary-gold)', fontSize: '0.8rem', fontWeight: 600, border: '1px solid var(--glass-border)', padding: '5px 12px', borderRadius: '5px' }}>
                        <ArrowLeft size={14} /> VOLVER
                    </div>

                    <div className="filter-group" style={{ display: 'flex', gap: '15px', alignItems: 'center' }}>
                        <MultiSelect
                            label="Año"
                            options={availableYears}
                            selected={filters.anio}
                            onChange={(vals) => setFilter('anio', vals)}
                        />
                        <MultiSelect
                            label="Mes"
                            options={MONTH_OPTIONS}
                            selected={filters.mes}
                            onChange={(vals) => setFilter('mes', vals)}
                        />
                    </div>

                    <div className={`status-pill ${isOnline ? 'online' : 'offline'}`}>
                        {isOnline ? 'MOTOR ONLINE' : 'MOTOR OFFLINE'}
                    </div>
                </div>
            </header>

            <main className="dashboard-container">
                {!isOnline && (
                    <div className="glass-panel" style={{ padding: '40px', textAlign: 'center', margin: '40px auto', maxWidth: '600px' }}>
                        <h3 style={{ color: 'var(--accent-wine)' }}>Motor Analítico Desconectado</h3>
                        <p style={{ marginTop: '10px', color: 'var(--text-muted)' }}>Por favor, inicie el servidor de base de datos para acceder a los tableros.</p>
                    </div>
                )}
                {isOnline && children}
            </main>


            <footer className="bi-footer">
                ANTONIO HERRERA S.A. | BUSINESS INTELLIGENCE PLATFORM v4.0 | POWERED BY ANTIGRAVITY
            </footer>
        </div>
    );
};

export default MainLayout;
