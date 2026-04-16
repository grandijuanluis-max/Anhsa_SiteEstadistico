import React from 'react';
import { BarChart as ReChartsBar, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell, LabelList } from 'recharts';

interface BarChartProps {
    data: any[];
    xAxisField: string;
    yAxisField: string;
    showDetails?: boolean;
}

const BarChart: React.FC<BarChartProps> = ({ data, xAxisField, yAxisField, showDetails = false }) => {
    return (
        <ResponsiveContainer width="100%" height="100%">
            <ReChartsBar data={data}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--glass-border)" vertical={false} />
                <XAxis
                    dataKey={xAxisField}
                    stroke="var(--text-muted)"
                    fontSize={12}
                    tickLine={false}
                    axisLine={false}
                />
                <YAxis
                    stroke="var(--text-muted)"
                    fontSize={12}
                    tickLine={false}
                    axisLine={false}
                    tickFormatter={(v) => v >= 1000 ? `$${v / 1000}k` : v}
                />
                <Tooltip
                    contentStyle={{ background: 'var(--bg-deep)', border: '1px solid var(--glass-border)', borderRadius: '8px' }}
                    itemStyle={{ color: 'var(--primary-gold)' }}
                />
                <Bar
                    dataKey={yAxisField}
                    fill="var(--primary-gold)"
                    radius={[4, 4, 0, 0]}
                    barSize={showDetails ? 60 : 40}
                >
                    {data.map((_, index) => (
                        <Cell key={`cell-${index}`} fill={index % 2 === 0 ? 'var(--primary-gold)' : 'rgba(251, 231, 194, 0.4)'} />
                    ))}
                    {showDetails && (
                        <LabelList
                            dataKey={yAxisField}
                            position="top"
                            fill="var(--text-main)"
                            fontSize={12}
                            formatter={(v: any) => v?.toLocaleString?.() || String(v)}
                        />
                    )}
                </Bar>
            </ReChartsBar>
        </ResponsiveContainer>
    );
};

export default BarChart;
