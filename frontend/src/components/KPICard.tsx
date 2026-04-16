import React from 'react';
import { TrendingUp } from 'lucide-react';
import GlassPanel from './GlassPanel';

interface KPICardProps {
    label: string;
    value: string | number;
    trend?: number;
    loading?: boolean;
}

const KPICard: React.FC<KPICardProps> = ({ label, value, trend, loading }) => {
    return (
        <GlassPanel className="kpi-card">
            <span className="kpi-label">{label}</span>
            <div style={{ display: 'flex', alignItems: 'baseline', gap: '10px' }}>
                <span className="kpi-value">{loading ? '...' : value}</span>
                {trend !== undefined && trend !== 0 && (
                    <span className={`kpi-trend ${trend >= 0 ? 'positive' : 'negative'}`}>
                        <TrendingUp
                            size={14}
                            style={{ transform: trend < 0 ? 'rotate(180deg)' : 'none' }}
                        />
                        {Math.abs(trend).toFixed(1)}%
                    </span>
                )}
            </div>
        </GlassPanel>
    );
};

export default KPICard;
