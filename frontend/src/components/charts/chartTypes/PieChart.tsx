import React from 'react';
import { PieChart as ReChartsPie, Pie, Cell, Tooltip, ResponsiveContainer, Legend } from 'recharts';

interface PieChartProps {
    data: any[];
    xAxisField: string; // Used for label/name
    yAxisField: string; // Used for value
    showDetails?: boolean;
}

const COLORS = ['#FBE7C2', '#C9B185', '#967F57', '#645232', '#322814'];

const PieChart: React.FC<PieChartProps> = ({ data, xAxisField, yAxisField, showDetails = false }) => {
    return (
        <ResponsiveContainer width="100%" height="100%">
            <ReChartsPie>
                <Pie
                    data={data}
                    cx="50%"
                    cy="50%"
                    innerRadius={60}
                    outerRadius={100}
                    fill="#8884d8"
                    paddingAngle={5}
                    dataKey={yAxisField}
                    nameKey={xAxisField}
                    label={showDetails ? { fill: 'var(--text-main)', fontSize: 10 } : false}
                >
                    {data.map((_, index) => (
                        <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                    ))}
                </Pie>
                <Tooltip
                    contentStyle={{ background: 'var(--bg-deep)', border: '1px solid var(--glass-border)', borderRadius: '8px' }}
                    itemStyle={{ color: 'var(--text-main)' }}
                />
                <Legend />
            </ReChartsPie>
        </ResponsiveContainer>
    );
};

export default PieChart;
