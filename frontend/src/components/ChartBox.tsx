import React, { useRef, useState } from 'react';
import { X } from 'lucide-react';
import GlassPanel from './GlassPanel';
import ExportMenu from './ExportMenu';

interface ChartBoxProps {
    title: string | React.ReactNode;
    children: React.ReactNode | ((showDetails: boolean) => React.ReactNode);
    height?: string | number;
    data?: any[]; // Data for XLSX/CSV export
    exportTitle?: string; // Title for the export file
}

const ChartBox: React.FC<ChartBoxProps> = ({ title, children, height = '320px', data, exportTitle }) => {
    const chartRef = useRef<HTMLDivElement>(null);
    const zoomChartRef = useRef<HTMLDivElement>(null);
    const [isZoomed, setIsZoomed] = useState(false);

    const renderContent = (showLabels: boolean) => {
        if (typeof children === 'function') {
            return children(showLabels);
        }
        return children;
    };

    return (
        <>
            <GlassPanel className="chart-box">
                <div
                    onDoubleClick={() => setIsZoomed(true)}
                    style={{ cursor: 'zoom-in', height: '100%', width: '100%' }}
                    title="Doble clic para ampliar y exportar"
                >
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '20px' }}>
                        <h3 style={{ margin: 0, color: 'var(--text-muted)', fontSize: '0.8rem', textTransform: 'uppercase', display: 'flex', alignItems: 'center', flex: 1, letterSpacing: '1px' }}>
                            {title}
                        </h3>
                    </div>
                    <div ref={chartRef} style={{ height, width: '100%', background: 'transparent' }}>
                        {renderContent(false)}
                    </div>
                </div>
            </GlassPanel>

            {isZoomed && (
                <div style={{
                    position: 'fixed',
                    top: 0,
                    left: 0,
                    width: '100vw',
                    height: '100vh',
                    background: 'rgba(0,0,0,0.9)',
                    backdropFilter: 'blur(10px)',
                    zIndex: 2000,
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    padding: '40px'
                }}>
                    <div style={{
                        width: '90%',
                        height: '90%',
                        background: 'var(--bg-deep)',
                        border: '1px solid var(--glass-border)',
                        borderRadius: '16px',
                        padding: '40px',
                        position: 'relative',
                        display: 'flex',
                        flexDirection: 'column'
                    }}>
                        <button
                            onClick={() => setIsZoomed(false)}
                            style={{
                                position: 'absolute',
                                top: '20px',
                                right: '20px',
                                background: 'rgba(255,255,255,0.05)',
                                border: '1px solid var(--glass-border)',
                                color: 'white',
                                padding: '8px',
                                borderRadius: '50%',
                                cursor: 'pointer',
                                zIndex: 10
                            }}
                        >
                            <X size={20} />
                        </button>

                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '30px' }}>
                            <h2 style={{ margin: 0, color: 'var(--primary-gold)', fontSize: '1.5rem', textTransform: 'uppercase', letterSpacing: '2px' }}>
                                {title}
                            </h2>
                            {data && (
                                <ExportMenu
                                    data={data}
                                    title={exportTitle || (typeof title === 'string' ? title : 'Export')}
                                    chartRef={zoomChartRef}
                                />
                            )}
                        </div>

                        <div style={{ display: 'flex', flexDirection: 'column', flex: 1, minHeight: 0, gap: '20px' }}>
                            <div ref={zoomChartRef} style={{ flex: 1, width: '100%', background: 'transparent', minHeight: 0 }}>
                                {renderContent(true)}
                            </div>

                            {data && data.length > 0 && (
                                <div style={{ flex: 1, overflowY: 'auto', borderTop: '1px solid var(--glass-border)', paddingTop: '20px' }}>
                                    <h3 style={{ color: 'var(--primary-gold)', fontSize: '1rem', marginBottom: '15px', textTransform: 'uppercase', letterSpacing: '1px' }}>Datos Agrupados</h3>
                                    <table style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left', fontSize: '0.85rem' }}>
                                        <thead>
                                            <tr style={{ background: 'rgba(255,255,255,0.02)', color: 'var(--text-muted)' }}>
                                                {Object.keys(data[0]).map(key => (
                                                    <th key={key} style={{ padding: '12px 15px', textTransform: 'uppercase', fontSize: '0.75rem', letterSpacing: '1px' }}>
                                                        {key === 'label' ? 'Etiqueta / Categoría' : key === 'value' ? 'Valor' : key}
                                                    </th>
                                                ))}
                                            </tr>
                                        </thead>
                                        <tbody>
                                            {data.map((row, idx) => (
                                                <tr key={idx} style={{ borderBottom: '1px solid rgba(255,255,255,0.05)' }} className="table-row-hover">
                                                    {Object.values(row).map((val, i) => (
                                                        <td key={i} style={{ padding: '12px 15px', color: 'var(--text-main)' }}>
                                                            {typeof val === 'number' ? new Intl.NumberFormat('es-AR', { maximumFractionDigits: 2 }).format(val) : String(val)}
                                                        </td>
                                                    ))}
                                                </tr>
                                            ))}
                                        </tbody>
                                    </table>
                                </div>
                            )}
                        </div>

                        <div style={{ marginTop: '20px', textAlign: 'center', color: 'var(--text-muted)', fontSize: '0.9rem' }}>
                            Vista detallada con valores y tabla de datos. Use el menú superior para exportar.
                        </div>
                    </div>
                </div>
            )}
        </>
    );
};

export default ChartBox;
