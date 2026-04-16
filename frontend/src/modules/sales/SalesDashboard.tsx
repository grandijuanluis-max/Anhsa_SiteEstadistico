import React, { useState, useEffect } from 'react';
import { Search, ChevronRight } from 'lucide-react';
import {
    AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, LabelList
} from 'recharts';
import { useBIStore } from '../../store/useBIStore';
import { biService } from '../../services/biService';
import KPICard from '../../components/KPICard';
import ChartBox from '../../components/ChartBox';
import GlassPanel from '../../components/GlassPanel';

import ChartEngine from '../../components/charts/ChartEngine';
import BarChart from '../../components/charts/chartTypes/BarChart';

const SalesDashboard: React.FC = () => {
    const { filters, activeTab, setLoading } = useBIStore();
    const [summary, setSummary] = useState<any>(null);
    const [series, setSeries] = useState<any[]>([]);
    const [rankings, setRankings] = useState<any[]>([]);
    const [clientRankings, setClientRankings] = useState<any[]>([]);
    const [productRankings, setProductRankings] = useState<any[]>([]);
    const [operativeData, setOperativeData] = useState<any[]>([]);

    const [rankingDim, setRankingDim] = useState('rubro');
    const [rankingMeas, setRankingMeas] = useState('monto_neto');

    // Analytical View State (A & B charts)
    const [analyticalADim, setAnalyticalADim] = useState('nombre_cliente');
    const [analyticalAMeas, setAnalyticalAMeas] = useState('monto_neto');
    const [analyticalAAsc, setAnalyticalAAsc] = useState(false);

    const [analyticalBDim, setAnalyticalBDim] = useState('descripcion_prod');
    const [analyticalBMeas, setAnalyticalBMeas] = useState('monto_neto');
    const [analyticalBAsc, setAnalyticalBAsc] = useState(false);

    // Operative View State
    const [visibleColumns, setVisibleColumns] = useState(['fecha', 'nombre_cliente', 'descripcion_prod', 'rubro', 'cantidad', 'monto_neto']);

    useEffect(() => {
        const fetchData = async () => {
            setLoading(true);
            try {
                const [sum, ser, ran] = await Promise.all([
                    biService.getSummary('sales', filters),
                    biService.getSeries('sales', filters),
                    biService.getRanking('sales', rankingDim, filters, rankingMeas)
                ]);
                setSummary(sum);
                setSeries(ser);
                setRankings(ran);

                if (activeTab === 'analytical') {
                    const [dataA, dataB] = await Promise.all([
                        biService.getRanking('sales', analyticalADim, filters, analyticalAMeas, analyticalAAsc),
                        biService.getRanking('sales', analyticalBDim, filters, analyticalBMeas, analyticalBAsc)
                    ]);
                    setClientRankings(dataA);
                    setProductRankings(dataB);
                }

                if (activeTab === 'operative') {
                    const op = await biService.getOperative('sales', filters);
                    setOperativeData(op);
                }
            } catch (err) {
                console.error("Sales Fetch Error:", err);
            } finally {
                setLoading(false);
            }
        };
        fetchData();
    }, [filters, activeTab, rankingDim, rankingMeas, analyticalADim, analyticalAMeas, analyticalBDim, analyticalBMeas, analyticalAAsc, analyticalBAsc]);

    const formatCurrency = (val: number) => {
        return new Intl.NumberFormat('es-AR', { style: 'currency', currency: 'ARS' }).format(val);
    };

    const DIM_OPTIONS = [
        { label: 'Rubros', value: 'rubro' },
        { label: 'Clientes', value: 'nombre_cliente' },
        { label: 'Productos', value: 'descripcion_prod' },
        { label: 'Proveedores', value: 'nombre_proveedor' },
        { label: 'Vendedores', value: 'vendedor_nombre' },
        { label: 'Canales', value: 'canal_id' },
    ];

    const MEAS_OPTIONS = [
        { label: 'Ventas ($)', value: 'monto_neto' },
        { label: 'Cantidad (Un)', value: 'cantidad' },
        { label: 'Rentabilidad (%)', value: 'rentab' },
        { label: 'Crecimiento (%)', value: 'monto_neto_growth' },
        { label: 'Cant. Clientes', value: 'nunique_cliente' },
    ];

    const MetricSelector = ({ value, onChange, options, isAsc, onToggleAsc }: any) => (
        <div style={{ display: 'flex', alignItems: 'center' }}>
            <select
                value={value}
                onChange={(e) => onChange(e.target.value)}
                style={{
                    background: 'rgba(255,255,255,0.05)',
                    color: 'var(--primary-gold)',
                    border: '1px solid var(--glass-border)',
                    fontSize: '0.65rem',
                    padding: '2px 8px',
                    borderRadius: '4px',
                    outline: 'none',
                    cursor: 'pointer',
                    marginLeft: '10px'
                }}
            >
                {options.map((opt: any) => (
                    <option key={opt.value} value={opt.value} style={{ background: 'var(--bg-deep)' }}>{opt.label}</option>
                ))}
            </select>
            {onToggleAsc && (
                <button
                    onClick={() => onToggleAsc(!isAsc)}
                    style={{
                        marginLeft: '5px',
                        background: 'none',
                        border: 'none',
                        cursor: 'pointer',
                        color: isAsc ? 'var(--primary-gold)' : 'var(--text-muted)',
                        fontSize: '0.6rem',
                        padding: '2px'
                    }}
                    title={isAsc ? "Orden Ascendente" : "Orden Descendente"}
                >
                    {isAsc ? '▲' : '▼'}
                </button>
            )}
        </div>
    );

    const QuickInsights = () => {
        const insights = [
            { label: 'Rentabilidad Proveedores', dim: 'nombre_proveedor', meas: 'rentab', asc: false },
            { label: 'Crecimiento por Rubro', dim: 'rubro', meas: 'monto_neto_growth', asc: false },
            { label: 'Fugas de Margen (Prod)', dim: 'descripcion_prod', meas: 'rentab', asc: true },
            { label: 'Concentración Clientes', dim: 'vendedor_id', meas: 'nunique_cliente', asc: false },
            { label: 'Mix de Canales', dim: 'canal_id', meas: 'monto_neto', asc: false },
        ];

        return (
            <div style={{ display: 'flex', gap: '10px', marginBottom: '20px', overflowX: 'auto', paddingBottom: '10px' }}>
                {insights.map((ins, i) => (
                    <button
                        key={i}
                        onClick={() => {
                            setAnalyticalADim(ins.dim);
                            setAnalyticalAMeas(ins.meas);
                            setAnalyticalAAsc(ins.asc);
                        }}
                        style={{
                            whiteSpace: 'nowrap',
                            background: 'rgba(251, 231, 194, 0.05)',
                            border: '1px solid var(--glass-border)',
                            color: 'var(--text-muted)',
                            padding: '6px 12px',
                            borderRadius: '15px',
                            fontSize: '0.7rem',
                            cursor: 'pointer',
                            transition: 'all 0.2s'
                        }}
                        onMouseEnter={(e: any) => e.target.style.borderColor = 'var(--primary-gold)'}
                        onMouseLeave={(e: any) => e.target.style.borderColor = 'var(--glass-border)'}
                    >
                        {ins.label}
                    </button>
                ))}
            </div>
        );
    };

    const getDynamicTitle = (dim: string, meas: string, isAsc: boolean) => {
        const d = DIM_OPTIONS.find(o => o.value === dim)?.label || dim;
        const m = MEAS_OPTIONS.find(o => o.value === meas)?.label || meas;
        const prefix = isAsc ? "Menor" : "Mayor";
        return `${prefix} ${m} por ${d}`;
    };

    const ColumnPicker = () => {
        const ALL_COLS = [
            { id: 'fecha', label: 'Fecha' },
            { id: 'nombre_cliente', label: 'Cliente' },
            { id: 'descripcion_prod', label: 'Producto' },
            { id: 'rubro', label: 'Rubro' },
            { id: 'vendedor_id', label: 'Vendedor' },
            { id: 'canal_id', label: 'Canal' },
            { id: 'cantidad', label: 'Cant.' },
            { id: 'monto_neto', label: 'Monto' },
            { id: 'margen_bruto', label: 'Margen' },
        ];

        return (
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px', padding: '15px 20px', borderBottom: '1px solid var(--glass-border)', background: 'rgba(255,255,255,0.01)' }}>
                <span style={{ fontSize: '0.7rem', color: 'var(--text-muted)', width: '100%', marginBottom: '5px', textTransform: 'uppercase', letterSpacing: '1px' }}>Columnas Visibles</span>
                {ALL_COLS.map(col => (
                    <button
                        key={col.id}
                        onClick={() => {
                            if (visibleColumns.includes(col.id)) {
                                setVisibleColumns(visibleColumns.filter(c => c !== col.id));
                            } else {
                                setVisibleColumns([...visibleColumns, col.id]);
                            }
                        }}
                        style={{
                            background: visibleColumns.includes(col.id) ? 'rgba(251, 231, 194, 0.1)' : 'transparent',
                            color: visibleColumns.includes(col.id) ? 'var(--primary-gold)' : 'var(--text-muted)',
                            border: `1px solid ${visibleColumns.includes(col.id) ? 'var(--primary-gold)' : 'var(--glass-border)'}`,
                            fontSize: '0.65rem',
                            padding: '4px 10px',
                            borderRadius: '12px',
                            cursor: 'pointer',
                            transition: 'all 0.2s ease'
                        }}
                    >
                        {col.label}
                    </button>
                ))}
            </div>
        );
    };

    return (
        <div className="view-executive animate-in">
            {activeTab === 'executive' && (
                <>
                    <h2 style={{ marginBottom: '30px', color: 'var(--text-muted)', fontSize: '1rem', textTransform: 'uppercase', letterSpacing: '2px' }}>
                        DASHBOARD COMERCIAL
                    </h2>
                    <div className="metrics-grid">
                        <KPICard
                            label="Ventas Netas"
                            value={summary ? formatCurrency(summary.total_sales) : '$0.00'}
                            trend={summary?.growth_pct}
                        />
                        <KPICard
                            label="Cantidad Vendida"
                            value={summary ? summary.total_qty.toLocaleString() : '0'}
                        />
                        <KPICard
                            label="Comprobantes emitidos"
                            value={summary ? summary.operations : '0'}
                        />
                    </div>

                    <div className="charts-layout">
                        <ChartBox
                            title="Distribución Mensual"
                            data={series}
                            exportTitle="Ventas_Mensuales"
                        >
                            {(showDetails) => (
                                <ResponsiveContainer width="100%" height="100%">
                                    <AreaChart data={series}>
                                        <defs>
                                            <linearGradient id="colorSales" x1="0" y1="0" x2="0" y2="1">
                                                <stop offset="5%" stopColor="var(--primary-gold)" stopOpacity={0.3} />
                                                <stop offset="95%" stopColor="var(--primary-gold)" stopOpacity={0} />
                                            </linearGradient>
                                        </defs>
                                        <CartesianGrid strokeDasharray="3 3" stroke="var(--glass-border)" vertical={false} />
                                        <XAxis dataKey="label" stroke="var(--text-muted)" fontSize={12} tickLine={false} axisLine={false} />
                                        <YAxis stroke="var(--text-muted)" fontSize={12} tickLine={false} axisLine={false} tickFormatter={(v) => `$${v / 1000}k`} />
                                        <Tooltip
                                            contentStyle={{ background: 'var(--bg-deep)', border: '1px solid var(--glass-border)', borderRadius: '8px' }}
                                            itemStyle={{ color: 'var(--primary-gold)' }}
                                        />
                                        <Area type="monotone" dataKey="value" stroke="var(--primary-gold)" fillOpacity={1} fill="url(#colorSales)" strokeWidth={3} />
                                        {showDetails && (
                                            <LabelList dataKey="value" position="top" fill="var(--text-main)" fontSize={12} formatter={(v: any) => `$${v?.toLocaleString()}`} />
                                        )}
                                    </AreaChart>
                                </ResponsiveContainer>
                            )}
                        </ChartBox>

                        <ChartBox
                            title={
                                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', width: '100%', paddingRight: '10px' }}>
                                    <span>Ranking de Ventas</span>
                                    <div style={{ display: 'flex', gap: '5px' }}>
                                        <MetricSelector value={rankingDim} onChange={setRankingDim} options={DIM_OPTIONS} />
                                        <MetricSelector value={rankingMeas} onChange={setRankingMeas} options={MEAS_OPTIONS} />
                                    </div>
                                </div>
                            }
                            data={rankings}
                            exportTitle="Ranking_Ventas"
                        >
                            {(showDetails) => (
                                <ResponsiveContainer width="100%" height="100%">
                                    <BarChart
                                        data={rankings}
                                        xAxisField="label"
                                        yAxisField="value"
                                        showDetails={showDetails}
                                    />
                                </ResponsiveContainer>
                            )}
                        </ChartBox>
                    </div>
                </>
            )}

            {activeTab === 'analytical' && (
                <div className="view-analytical">
                    <GlassPanel style={{ padding: '30px', marginBottom: '25px' }}>
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                            <h3>Análisis Multidimensional (VENTAS)</h3>
                            <div className="search-box glass-panel" style={{ display: 'flex', alignItems: 'center', padding: '8px 15px' }}>
                                <Search size={16} color="var(--text-muted)" style={{ marginRight: '10px' }} />
                                <input
                                    type="text"
                                    placeholder="Filtrar por nombre..."
                                    style={{ background: 'transparent', border: 'none', color: 'white', outline: 'none', fontSize: '0.9rem' }}
                                />
                            </div>
                        </div>
                    </GlassPanel>
                    <QuickInsights />
                    {/* Analytical charts using real data */}
                    <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '25px' }}>
                        <ChartBox
                            title={
                                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', width: '100%', paddingRight: '10px' }}>
                                    <span style={{ fontSize: '0.8rem', textTransform: 'uppercase' }}>{getDynamicTitle(analyticalADim, analyticalAMeas, analyticalAAsc)}</span>
                                    <div style={{ display: 'flex', gap: '5px' }}>
                                        <MetricSelector value={analyticalADim} onChange={setAnalyticalADim} options={DIM_OPTIONS} />
                                        <MetricSelector value={analyticalAMeas} onChange={setAnalyticalAMeas} options={MEAS_OPTIONS} isAsc={analyticalAAsc} onToggleAsc={setAnalyticalAAsc} />
                                    </div>
                                </div>
                            }
                            data={clientRankings}
                            exportTitle="Analisis_A"
                        >
                            <ResponsiveContainer width="100%" height="100%">
                                <BarChart
                                    data={clientRankings}
                                    xAxisField="label"
                                    yAxisField="value"
                                />
                            </ResponsiveContainer>
                        </ChartBox>

                        <ChartBox
                            title={
                                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', width: '100%', paddingRight: '10px' }}>
                                    <span style={{ fontSize: '0.8rem', textTransform: 'uppercase' }}>{getDynamicTitle(analyticalBDim, analyticalBMeas, analyticalBAsc)}</span>
                                    <div style={{ display: 'flex', gap: '5px' }}>
                                        <MetricSelector value={analyticalBDim} onChange={setAnalyticalBDim} options={DIM_OPTIONS} />
                                        <MetricSelector value={analyticalBMeas} onChange={setAnalyticalBMeas} options={MEAS_OPTIONS} isAsc={analyticalBAsc} onToggleAsc={setAnalyticalBAsc} />
                                    </div>
                                </div>
                            }
                            data={productRankings}
                            exportTitle="Analisis_B"
                        >
                            <ResponsiveContainer width="100%" height="100%">
                                <BarChart
                                    data={productRankings}
                                    xAxisField="label"
                                    yAxisField="value"
                                />
                            </ResponsiveContainer>
                        </ChartBox>
                    </div>
                </div>
            )}

            {activeTab === 'dynamic' && (
                <div className="view-dynamic animate-in">
                    <ChartEngine module="sales" />
                </div>
            )}

            {activeTab === 'operative' && (
                <div className="view-operative">
                    <GlassPanel style={{ padding: '0', overflow: 'hidden' }}>
                        <div style={{ padding: '20px', borderBottom: '1px solid var(--glass-border)', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                            <h3 style={{ fontSize: '1rem' }}>Capa Atómica: Detalle Comercial</h3>
                            <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)', padding: '4px 8px', background: 'rgba(255,255,255,0.05)', borderRadius: '4px' }}>
                                Dataset: {operativeData.length} registros
                            </span>
                        </div>
                        <ColumnPicker />
                        <div style={{ overflowX: 'auto' }}>
                            <table style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left', fontSize: '0.85rem' }}>
                                <thead>
                                    <tr style={{ background: 'rgba(255,255,255,0.02)', color: 'var(--text-muted)' }}>
                                        {visibleColumns.includes('fecha') && <th style={{ padding: '15px 20px' }}>FECHA</th>}
                                        {visibleColumns.includes('nombre_cliente') && <th style={{ padding: '15px 20px' }}>CLIENTE</th>}
                                        {visibleColumns.includes('descripcion_prod') && <th style={{ padding: '15px 20px' }}>PRODUCTO</th>}
                                        {visibleColumns.includes('rubro') && <th style={{ padding: '15px 20px' }}>RUBRO</th>}
                                        {visibleColumns.includes('vendedor_id') && <th style={{ padding: '15px 20px' }}>VENDEDOR</th>}
                                        {visibleColumns.includes('canal_id') && <th style={{ padding: '15px 20px' }}>CANAL</th>}
                                        {visibleColumns.includes('cantidad') && <th style={{ padding: '15px 20px' }}>CANT.</th>}
                                        {visibleColumns.includes('monto_neto') && <th style={{ padding: '15px 20px' }}>MONTO</th>}
                                        {visibleColumns.includes('margen_bruto') && <th style={{ padding: '15px 20px' }}>MARGEN</th>}
                                        <th style={{ padding: '15px 20px' }}></th>
                                    </tr>
                                </thead>
                                <tbody>
                                    {operativeData.map((row, idx) => (
                                        <tr key={idx} style={{ borderBottom: '1px solid var(--glass-border)' }} className="table-row-hover">
                                            {visibleColumns.includes('fecha') && <td style={{ padding: '15px 20px' }}>{new Date(row.fecha).toLocaleDateString()}</td>}
                                            {visibleColumns.includes('nombre_cliente') && <td style={{ padding: '15px 20px' }}>{row.nombre_cliente}</td>}
                                            {visibleColumns.includes('descripcion_prod') && <td style={{ padding: '15px 20px' }}>{row.descripcion_prod}</td>}
                                            {visibleColumns.includes('rubro') && <td style={{ padding: '15px 20px' }}>{row.rubro}</td>}
                                            {visibleColumns.includes('vendedor_id') && <td style={{ padding: '15px 20px' }}>{row.vendedor_id}</td>}
                                            {visibleColumns.includes('canal_id') && <td style={{ padding: '15px 20px' }}>{row.canal_id}</td>}
                                            {visibleColumns.includes('cantidad') && <td style={{ padding: '15px 20px' }}>{row.cantidad}</td>}
                                            {visibleColumns.includes('monto_neto') && <td style={{ padding: '15px 20px', color: 'var(--primary-gold)', fontWeight: 600 }}>{formatCurrency(row.monto_neto)}</td>}
                                            {visibleColumns.includes('margen_bruto') && <td style={{ padding: '15px 20px' }}>{formatCurrency(row.margen_bruto)}</td>}
                                            <td style={{ padding: '15px 20px' }}><ChevronRight size={14} color="var(--text-muted)" /></td>
                                        </tr>
                                    ))}
                                </tbody>
                            </table>
                        </div>
                    </GlassPanel>
                </div>
            )}
        </div>
    );
};

export default SalesDashboard;
