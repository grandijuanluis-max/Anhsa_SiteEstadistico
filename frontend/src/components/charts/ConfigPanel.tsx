import DraggableItem from './DraggableItem';
import type { Dimension, Measure } from './types';

interface ConfigPanelProps {
    dimensions: Dimension[];
    measures: Measure[];
}

const ConfigPanel: React.FC<ConfigPanelProps> = ({ dimensions, measures }) => {
    return (
        <div style={{ width: '280px', display: 'flex', flexDirection: 'column', gap: '20px' }}>
            <div className="glass-panel" style={{ padding: '20px' }}>
                <h4 style={{ fontSize: '0.8rem', color: 'var(--text-muted)', marginBottom: '15px', textTransform: 'uppercase' }}>Dimensiones</h4>
                {dimensions.map(d => (
                    <DraggableItem key={d.id} id={d.id} label={d.label} type="dimension" />
                ))}
            </div>

            <div className="glass-panel" style={{ padding: '20px' }}>
                <h4 style={{ fontSize: '0.8rem', color: 'var(--text-muted)', marginBottom: '15px', textTransform: 'uppercase' }}>Medidas</h4>
                {measures.map(m => (
                    <DraggableItem key={m.id} id={m.id} label={m.label} type="measure" />
                ))}
            </div>
        </div>
    );
};

export default ConfigPanel;
