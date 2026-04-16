import { useDroppable } from '@dnd-kit/core';

interface ChartDropZoneProps {
    id: string;
    label: string;
    item?: { label: string };
    placeholder?: string;
}

const ChartDropZone: React.FC<ChartDropZoneProps> = ({ id, label, item, placeholder }) => {
    const { isOver, setNodeRef } = useDroppable({
        id: id,
    });

    const style = {
        background: isOver ? 'rgba(251, 231, 194, 0.1)' : 'rgba(255, 255, 255, 0.05)',
        border: isOver ? '1px dashed var(--primary-gold)' : '1px dashed var(--glass-border)',
        padding: '15px',
        borderRadius: '8px',
        transition: 'all 0.2s ease',
        minHeight: '60px',
        display: 'flex',
        flexDirection: 'column' as const,
        gap: '5px'
    };

    return (
        <div style={{ flex: 1 }}>
            <span style={{ fontSize: '0.7rem', color: 'var(--text-muted)', textTransform: 'uppercase', marginBottom: '5px', display: 'block' }}>
                {label}
            </span>
            <div ref={setNodeRef} style={style}>
                {item ? (
                    <div className="glass-panel" style={{ padding: '8px 12px', background: 'var(--primary-gold)', color: 'var(--bg-deep)', borderRadius: '4px', fontSize: '0.8rem', fontWeight: 600 }}>
                        {item.label}
                    </div>
                ) : (
                    <span style={{ color: 'var(--text-muted)', fontSize: '0.75rem', textAlign: 'center', marginTop: '10px' }}>
                        {placeholder || 'Arrastre aquí'}
                    </span>
                )}
            </div>
        </div>
    );
};

export default ChartDropZone;
