import React, { useState, useRef, useEffect } from 'react';
import { Check, ChevronDown, Search } from 'lucide-react';
import GlassPanel from './GlassPanel';

interface MultiSelectProps {
    label: string;
    options: { label: string; value: any }[];
    selected: any[];
    onChange: (values: any[]) => void;
    placeholder?: string;
}

const MultiSelect: React.FC<MultiSelectProps> = ({ label, options, selected, onChange, placeholder = "Seleccionar..." }) => {
    const [isOpen, setIsOpen] = useState(false);
    const [searchTerm, setSearchTerm] = useState('');
    const containerRef = useRef<HTMLDivElement>(null);

    useEffect(() => {
        const handleClickOutside = (event: MouseEvent) => {
            if (containerRef.current && !containerRef.current.contains(event.target as Node)) {
                setIsOpen(false);
            }
        };
        document.addEventListener('mousedown', handleClickOutside);
        return () => document.removeEventListener('mousedown', handleClickOutside);
    }, []);

    const toggleOption = (val: any) => {
        const newSelected = selected.includes(val)
            ? selected.filter(v => v !== val)
            : [...selected, val];
        onChange(newSelected);
    };

    const filteredOptions = options.filter(opt =>
        opt.label.toLowerCase().includes(searchTerm.toLowerCase())
    );

    return (
        <div className="multiselect-container" ref={containerRef} style={{ position: 'relative', minWidth: '160px' }}>
            <span style={{ fontSize: '0.7rem', color: 'var(--text-muted)', textTransform: 'uppercase', marginBottom: '4px', display: 'block' }}>
                {label}
            </span>
            <div
                className="multiselect-trigger glass-panel"
                onClick={() => setIsOpen(!isOpen)}
                style={{
                    padding: '8px 12px',
                    display: 'flex',
                    justifyContent: 'space-between',
                    alignItems: 'center',
                    cursor: 'pointer',
                    fontSize: '0.8rem',
                    minHeight: '36px',
                    borderColor: isOpen ? 'var(--primary-gold)' : 'var(--glass-border)',
                    background: 'rgba(255,255,255,0.03)'
                }}
            >
                <div style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', maxWidth: '120px' }}>
                    {selected.length === 0 ? placeholder : `${selected.length} seleccionados`}
                </div>
                <ChevronDown size={14} color="var(--primary-gold)" style={{ transform: isOpen ? 'rotate(180deg)' : 'none', transition: 'transform 0.2s' }} />
            </div>

            {isOpen && (
                <GlassPanel
                    style={{
                        position: 'absolute',
                        top: 'calc(100% + 5px)',
                        left: 0,
                        width: '240px',
                        zIndex: 1000,
                        padding: '10px',
                        maxHeight: '300px',
                        display: 'flex',
                        flexDirection: 'column'
                    }}
                >
                    <div className="search-box" style={{ display: 'flex', alignItems: 'center', background: 'rgba(255,255,255,0.05)', padding: '5px 10px', borderRadius: '6px', marginBottom: '10px' }}>
                        <Search size={14} color="var(--text-muted)" />
                        <input
                            type="text"
                            placeholder="Buscar..."
                            value={searchTerm}
                            onChange={(e) => setSearchTerm(e.target.value)}
                            style={{ background: 'transparent', border: 'none', color: 'white', padding: '5px', fontSize: '0.8rem', width: '100%', outline: 'none' }}
                        />
                    </div>

                    <div style={{ overflowY: 'auto', flex: 1, paddingRight: '5px' }}>
                        {filteredOptions.length === 0 && (
                            <div style={{ padding: '10px', color: 'var(--text-muted)', fontSize: '0.8rem', textAlign: 'center' }}>No hay resultados</div>
                        )}
                        {filteredOptions.map(opt => (
                            <div
                                key={opt.value}
                                onClick={() => toggleOption(opt.value)}
                                style={{
                                    padding: '8px 10px',
                                    borderRadius: '6px',
                                    cursor: 'pointer',
                                    display: 'flex',
                                    justifyContent: 'space-between',
                                    alignItems: 'center',
                                    background: selected.includes(opt.value) ? 'rgba(251, 231, 194, 0.1)' : 'transparent',
                                    transition: 'background 0.2s',
                                    marginBottom: '2px'
                                }}
                                className="option-hover"
                            >
                                <span style={{ fontSize: '0.8rem', color: selected.includes(opt.value) ? 'var(--primary-gold)' : 'white' }}>{opt.label}</span>
                                {selected.includes(opt.value) && <Check size={14} color="var(--primary-gold)" />}
                            </div>
                        ))}
                    </div>

                    {selected.length > 0 && (
                        <div
                            onClick={() => onChange([])}
                            style={{
                                borderTop: '1px solid var(--glass-border)',
                                marginTop: '10px',
                                paddingTop: '8px',
                                textAlign: 'center',
                                color: 'var(--accent-wine)',
                                fontSize: '0.7rem',
                                fontWeight: 600,
                                cursor: 'pointer'
                            }}
                        >
                            LIMPIAR SELECCIÓN
                        </div>
                    )}
                </GlassPanel>
            )}
        </div>
    );
};

export default MultiSelect;
