import React from 'react';
import { LineChart as ReChartsLine, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, LabelList } from 'recharts';

interface LineChartProps {
    data: any[];
    xAxisField: string;
    yAxisField: string;
    showDetails?: boolean;
}

const LineChart: React.FC<LineChartProps> = ({ data, xAxisField, yAxisField, showDetails = false }) => {
    return (
        <ResponsiveContainer width="100%" height="100%">
            <ReChartsLine data={data}>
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
                <Line
                    type="monotone"
                    dataKey={yAxisField}
                    stroke="var(--primary-gold)"
                    strokeWidth={3}
                    dot={{ r: 4, fill: 'var(--primary-gold)' }}
                    activeDot={{ r: 6, stroke: 'var(--bg-deep)', strokeWidth: 2 }}
                >
                    {showDetails && (
                        <LabelList
                            dataKey={yAxisField}
                            position="top"
                            fill="var(--text-main)"
                            fontSize={12}
                            formatter={(v: any) => v?.toLocaleString?.() || String(v)}
                        />
                    )}
                </Line>
            </ReChartsLine>
        </ResponsiveContainer>
    );
};

export default LineChart;
