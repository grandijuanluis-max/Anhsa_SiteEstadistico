import { useState, useEffect } from 'react';
import {
    DndContext,
    useSensor,
    useSensors,
    PointerSensor
} from '@dnd-kit/core';
import type { DragEndEvent } from '@dnd-kit/core';
import { BarChart3, TrendingUp, PieChart as PieIcon, Settings2, Database } from 'lucide-react';
import type { Dimension, Measure, ChartConfig, ChartType } from './types';
import ConfigPanel from './ConfigPanel';
import ChartDropZone from './ChartDropZone';
import ChartRenderer from './ChartRenderer';
import { biService } from '../../services/biService';
import { useBIStore } from '../../store/useBIStore';
import GlassPanel from '../GlassPanel';
import ChartBox from '../ChartBox';

interface ChartEngineProps {
    module: 'sales' | 'purchases';
}

const ChartEngine: React.FC<ChartEngineProps> = ({ module }) => {
    const { filters, setLoading } = useBIStore();
    const [data, setData] = useState<any[]>([]);
    const [config, setConfig] = useState<ChartConfig>({
        type: 'bar',
    });

    const sensors = useSensors(
        useSensor(PointerSensor, {
            activationConstraint: {
                distance: 8,
            },
        })
    );

    // Dynamic dimensions/measures based on module
    const dimensions: Dimension[] = module === 'sales'
        ? [
            { id: 'dim-cliente', label: 'Cliente', field: 'nombre_cliente' },
            { id: 'dim-rubro', label: 'Rubro', field: 'rubro' },
            { id: 'dim-subrubro', label: 'Subrubro', field: 'subrubro' },
            { id: 'dim-vendedor', label: 'Vendedor', field: 'vendedor_id' },
            { id: 'dim-canal', label: 'Canal', field: 'canal_id' },
            { id: 'dim-producto', label: 'Producto', field: 'descripcion_prod' },
            { id: 'dim-proveedor', label: 'Proveedor', field: 'nombre_proveedor' },
        ]
        : [
            { id: 'dim-proveedor', label: 'Proveedor', field: 'nombre_proveedor' },
            { id: 'dim-rubro', label: 'Rubro', field: 'rubro' },
            { id: 'dim-subrubro', label: 'Subrubro', field: 'subrubro' },
            { id: 'dim-producto', label: 'Producto', field: 'descripcion_prod' },
        ];

    const measures: Measure[] = module === 'sales'
        ? [
            { id: 'meas-ventas', label: 'Ventas Netas', field: 'monto_neto' },
            { id: 'meas-cantidad', label: 'Cantidad Vendida', field: 'cantidad' },
            { id: 'meas-rentab', label: 'Rentabilidad (%)', field: 'rentab' },
        ]
        : [
            { id: 'meas-gastos', label: 'Gastos Totales', field: 'monto_neto' },
            { id: 'meas-cantidad', label: 'Cantidad Comprada', field: 'cantidad' },
        ];

    const handleDragEnd = (event: DragEndEvent) => {
        const { active, over } = event;
        if (!over) return;

        const activeData = active.data.current;
        if (!activeData) return;

        if (over.id === 'xAxis' && activeData.type === 'dimension') {
            const dim = dimensions.find(d => d.id === active.id);
            if (dim) setConfig(prev => ({ ...prev, xAxis: dim }));
        }

        if (over.id === 'yAxis' && activeData.type === 'measure') {
            const meas = measures.find(m => m.id === active.id);
            if (meas) setConfig(prev => ({ ...prev, yAxis: meas }));
        }
    };

    useEffect(() => {
        if (config.xAxis && config.yAxis) {
            fetchDynamicData();
        }
    }, [config.xAxis, config.yAxis, config.type, filters]);

    const fetchDynamicData = async () => {
        setLoading(true);
        try {
            // Updated to pass the selected measure parameter
            const res = await biService.getRanking(module, config.xAxis!.field, filters, config.yAxis!.field);
            setData(res);
        } catch (err) {
            console.error("Dynamic Fetch Error:", err);
        } finally {
            setLoading(false);
        }
    };

    const setChartType = (type: ChartType) => setConfig(prev => ({ ...prev, type }));

    return (
        <DndContext sensors={sensors} onDragEnd={handleDragEnd}>
            <div style={{ display: 'flex', gap: '25px', width: '100%', minHeight: '600px' }}>
                {/* Left Panel: Field Selection */}
                <ConfigPanel dimensions={dimensions} measures={measures} />

                {/* Right Content: Config Area & Chart */}
                <div style={{ flex: 1, display: 'flex', flexDirection: 'column', gap: '20px' }}>

                    {/* Top Bar: Drop Zones & Types */}
                    <GlassPanel style={{ padding: '20px', display: 'flex', gap: '30px', alignItems: 'flex-end' }}>
                        <ChartDropZone
                            id="xAxis"
                            label="Eje X (Dimensión)"
                            item={config.xAxis}
                            placeholder="Suelte dimensión aquí"
                        />
                        <ChartDropZone
                            id="yAxis"
                            label="Eje Y (Medida)"
                            item={config.yAxis}
                            placeholder="Suelte medida aquí"
                        />

                        <div style={{ display: 'flex', flexDirection: 'column', gap: '5px' }}>
                            <span style={{ fontSize: '0.7rem', color: 'var(--text-muted)', textTransform: 'uppercase' }}>Tipo de Gráfico</span>
                            <div style={{ display: 'flex', gap: '5px', background: 'rgba(255,255,255,0.05)', padding: '5px', borderRadius: '8px' }}>
                                <button
                                    onClick={() => setChartType('bar')}
                                    style={{ background: config.type === 'bar' ? 'var(--primary-gold)' : 'transparent', color: config.type === 'bar' ? 'var(--bg-deep)' : 'white', border: 'none', padding: '8px', borderRadius: '4px', cursor: 'pointer' }}
                                >
                                    <BarChart3 size={18} />
                                </button>
                                <button
                                    onClick={() => setChartType('line')}
                                    style={{ background: config.type === 'line' ? 'var(--primary-gold)' : 'transparent', color: config.type === 'line' ? 'var(--bg-deep)' : 'white', border: 'none', padding: '8px', borderRadius: '4px', cursor: 'pointer' }}
                                >
                                    <TrendingUp size={18} />
                                </button>
                                <button
                                    onClick={() => setChartType('pie')}
                                    style={{ background: config.type === 'pie' ? 'var(--primary-gold)' : 'transparent', color: config.type === 'pie' ? 'var(--bg-deep)' : 'white', border: 'none', padding: '8px', borderRadius: '4px', cursor: 'pointer' }}
                                >
                                    <PieIcon size={18} />
                                </button>
                            </div>
                        </div>
                    </GlassPanel>

                    {/* Chart Rendering Area */}
                    <GlassPanel style={{ flex: 1, padding: '30px', position: 'relative' }}>
                        <div style={{ position: 'absolute', top: '20px', right: '30px', color: 'var(--text-muted)', fontSize: '0.7rem', display: 'flex', alignItems: 'center', gap: '15px', zIndex: 10 }}>
                            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                                <Database size={14} /> LIVE ANALYTICS ENGINE
                            </div>
                        </div>
                        {config.xAxis && config.yAxis ? (
                            <div style={{ padding: '10px 0', height: '100%' }}>
                                <ChartBox
                                    title={`${config.yAxis.label} por ${config.xAxis.label}`}
                                    data={data}
                                    exportTitle={`${config.yAxis.label}_por_${config.xAxis.label}`}
                                    height="450px"
                                >
                                    {(showDetails) => (
                                        <div style={{ height: '100%', width: '100%', background: 'transparent' }}>
                                            <ChartRenderer config={config} data={data} showDetails={showDetails} />
                                        </div>
                                    )}
                                </ChartBox>
                            </div>
                        ) : (
                            <div style={{ height: '400px', width: '100%', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: '20px' }}>
                                <Settings2 size={48} color="var(--glass-border)" className="spin-slow" />
                                <p style={{ color: 'var(--text-muted)', fontSize: '0.9rem' }}>Configure dimensiones y medidas para generar el reporte visual</p>
                            </div>
                        )}
                    </GlassPanel>
                </div>
            </div>
        </DndContext>
    );
};

export default ChartEngine;
