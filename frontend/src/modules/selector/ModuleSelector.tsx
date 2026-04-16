import React from 'react';
import { BarChart3, ShoppingBag } from 'lucide-react';
import { useBIStore } from '../../store/useBIStore';

const LOGO_URL = '/assets/logo.png';
const HERO_WINE = '/assets/hero_wine.png';

const ModuleSelector: React.FC = () => {
    const { setModule } = useBIStore();

    return (
        <div className="module-selector-container">
            <img src={HERO_WINE} className="hero-background" alt="Wine Background" />
            <div className="hero-overlay"></div>

            <div className="module-title animate-in">
                <img src={LOGO_URL} style={{ height: '180px', marginBottom: '10px' }} alt="Logo AH" />
                <h2 style={{
                    fontSize: '3rem',
                    fontFamily: "'Birthstone Bounce', cursive",
                    color: 'var(--primary-gold)',
                    opacity: 0.9,
                    letterSpacing: '1px'
                }}>Distribuimos Calidad</h2>
                <p style={{ marginTop: '10px', opacity: 0.8 }}>Seleccione el cubo analítico para comenzar la gestión de datos</p>
            </div>

            <div className="module-grid">
                <div className="glass-panel module-card animate-in" onClick={() => setModule('sales')} style={{ animationDelay: '0.1s' }}>
                    <div className="module-icon"><BarChart3 size={32} /></div>
                    <h3>VENTAS</h3>
                    <p>Análisis de facturación, tickets, rankings de clientes y evolución comercial.</p>
                </div>
                <div className="glass-panel module-card animate-in" onClick={() => setModule('purchases')} style={{ animationDelay: '0.2s' }}>
                    <div className="module-icon"><ShoppingBag size={32} /></div>
                    <h3>COMPRAS</h3>
                    <p>Gestión de gastos, proveedores, variación de costos y auditoría operativa.</p>
                </div>
            </div>

            <footer style={{ position: 'absolute', bottom: '30px', color: 'var(--text-muted)', fontSize: '0.8rem' }}>
                ANTONIO HERRERA S.A. © {new Date().getFullYear()} | DISTRIBUYENDO CALIDAD
            </footer>
        </div>
    );
};

export default ModuleSelector;
