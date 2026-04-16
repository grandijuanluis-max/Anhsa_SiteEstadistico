import React from 'react';
import type { ChartConfig } from './types';
import BarChart from './chartTypes/BarChart';
import LineChart from './chartTypes/LineChart';
import PieChart from './chartTypes/PieChart';

interface ChartRendererProps {
    config: ChartConfig;
    data: any[];
    showDetails?: boolean;
}

const ChartRenderer: React.FC<ChartRendererProps> = ({ config, data, showDetails = false }) => {
    if (!config.xAxis || !config.yAxis) {
        return (
            <div style={{ height: '100%', display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--text-muted)' }}>
                Configure el Eje X y Eje Y para visualizar el gráfico
            </div>
        );
    }

    if (data.length === 0) {
        return (
            <div style={{ height: '100%', display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--text-muted)' }}>
                No hay datos disponibles para esta combinación
            </div>
        );
    }

    const chartProps = {
        data,
        xAxisField: 'label',
        yAxisField: 'value',
        showDetails
    };

    switch (config.type) {
        case 'bar':
            return <BarChart {...chartProps} />;
        case 'line':
            return <LineChart {...chartProps} />;
        case 'pie':
            return <PieChart {...chartProps} />;
        default:
            return null;
    }
}

export default ChartRenderer;
