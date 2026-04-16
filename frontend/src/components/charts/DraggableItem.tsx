import React from 'react';
import { useDraggable } from '@dnd-kit/core';
import { CSS } from '@dnd-kit/utilities';

interface DraggableItemProps {
    id: string;
    label: string;
    type: 'dimension' | 'measure';
}

const DraggableItem: React.FC<DraggableItemProps> = ({ id, label, type }) => {
    const { attributes, listeners, setNodeRef, transform } = useDraggable({
        id: id,
        data: { label, type }
    });

    const style = {
        transform: CSS.Translate.toString(transform),
        cursor: 'grab',
        padding: '10px 15px',
        background: 'rgba(255,255,255,0.05)',
        border: '1px solid var(--glass-border)',
        borderRadius: '6px',
        fontSize: '0.85rem',
        color: 'var(--text-main)',
        display: 'flex',
        alignItems: 'center',
        gap: '10px',
        transition: 'border 0.2s',
        marginBottom: '8px'
    };

    return (
        <div ref={setNodeRef} style={style} {...listeners} {...attributes}>
            <div style={{ width: '8px', height: '8px', borderRadius: '2px', background: type === 'dimension' ? 'var(--primary-gold)' : 'var(--accent-wine)' }} />
            {label}
        </div>
    );
};

export default DraggableItem;
