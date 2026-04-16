import React, { useState } from 'react';
import { Download, FileDown, FileSpreadsheet, FileText } from 'lucide-react';
import * as XLSX from 'xlsx';
import { jsPDF } from 'jspdf';
import html2canvas from 'html2canvas';
import ExcelJS from 'exceljs';
import { saveAs } from 'file-saver';
import autoTable from 'jspdf-autotable';

interface ExportMenuProps {
    data: any[];
    title: string;
    chartRef?: React.RefObject<HTMLDivElement | null>;
}

const ExportMenu: React.FC<ExportMenuProps> = ({ data, title, chartRef }) => {
    const [isOpen, setIsOpen] = useState(false);

    const exportToExcel = async (ext: 'xlsx' | 'xls' | 'csv') => {
        try {
            if (ext === 'csv') {
                const worksheet = XLSX.utils.json_to_sheet(data);
                const workbook = XLSX.utils.book_new();
                XLSX.utils.book_append_sheet(workbook, worksheet, "Data");
                const fileName = `${title.replace(/\s+/g, '_')}_${new Date().toISOString().split('T')[0]}.csv`;
                XLSX.writeFile(workbook, fileName, { bookType: 'csv' });
                setIsOpen(false);
                return;
            }

            const workbook = new ExcelJS.Workbook();
            const worksheet = workbook.addWorksheet('Reporte');

            // Add Title
            worksheet.mergeCells('A1:E1');
            const titleRow = worksheet.getRow(1);
            titleRow.getCell(1).value = title.toUpperCase();
            titleRow.getCell(1).font = { bold: true, size: 16, color: { argb: 'D4AF37' } };
            titleRow.getCell(1).alignment = { horizontal: 'center' };
            worksheet.addRow([]);

            let startDataRow = 3;

            // Capture and add image
            if (chartRef?.current) {
                const canvas = await html2canvas(chartRef.current, {
                    backgroundColor: '#0a0a0a',
                    scale: 2,
                    logging: false,
                    useCORS: true
                });
                const base64Image = canvas.toDataURL('image/png');
                const imageId = workbook.addImage({
                    base64: base64Image,
                    extension: 'png',
                });

                worksheet.addImage(imageId, {
                    tl: { col: 0, row: 2 },
                    ext: { width: 800, height: 400 }
                });
                startDataRow = 25; // Push table down
            }

            // Add Data Table
            if (data.length > 0) {
                const headers = Object.keys(data[0]);
                const dataStartRow = worksheet.getRow(startDataRow);
                headers.forEach((h, i) => {
                    dataStartRow.getCell(i + 1).value = h.toUpperCase();
                    dataStartRow.getCell(i + 1).font = { bold: true, color: { argb: 'FFFFFF' } };
                    dataStartRow.getCell(i + 1).fill = { type: 'pattern', pattern: 'solid', fgColor: { argb: 'D4AF37' } };
                });

                data.forEach((row) => {
                    const rowData = headers.map(h => row[h]);
                    worksheet.addRow(rowData);
                });

                // Set column widths
                headers.forEach((_, i) => {
                    worksheet.getColumn(i + 1).width = 20;
                });
            }

            const buffer = await workbook.xlsx.writeBuffer();
            const fileName = `${title.replace(/\s+/g, '_')}_${new Date().toISOString().split('T')[0]}.${ext}`;
            saveAs(new Blob([buffer]), fileName);

        } catch (error) {
            console.error("Excel Export Error:", error);
        }
        setIsOpen(false);
    };

    const exportToPDF = async () => {
        if (!chartRef?.current) return;

        try {
            const canvas = await html2canvas(chartRef.current, {
                backgroundColor: '#0a0a0a',
                scale: 2,
                logging: false,
                useCORS: true
            });

            const imgData = canvas.toDataURL('image/png');
            const pdf = new jsPDF({
                orientation: 'landscape',
                unit: 'px',
                format: 'a4'
            });

            const pageWidth = pdf.internal.pageSize.getWidth();

            // Add Title
            pdf.setTextColor(212, 175, 55);
            pdf.setFontSize(18);
            pdf.text(title.toUpperCase(), pageWidth / 2, 30, { align: 'center' });

            // Add Image
            const imgWidth = pageWidth - 40;
            const imgHeight = (canvas.height * imgWidth) / canvas.width;
            pdf.addImage(imgData, 'PNG', 20, 50, imgWidth, imgHeight);

            // Add Table underneath
            if (data.length > 0) {
                const headers = Object.keys(data[0]);
                const body = data.map(item => headers.map(h => item[h]));

                autoTable(pdf, {
                    startY: 50 + imgHeight + 20,
                    head: [headers.map(h => h.toUpperCase())],
                    body: body,
                    theme: 'grid',
                    headStyles: { fillColor: [212, 175, 55], textColor: [255, 255, 255] },
                    styles: { fontSize: 8 },
                    margin: { horizontal: 20 }
                });
            }

            pdf.save(`${title.replace(/\s+/g, '_')}_${new Date().toISOString().split('T')[0]}.pdf`);
        } catch (err) {
            console.error("PDF Export Error:", err);
        }
        setIsOpen(false);
    };

    return (
        <div style={{ position: 'relative', zIndex: 100 }}>
            <button
                onClick={() => setIsOpen(!isOpen)}
                className="export-trigger"
                title="Exportar Reporte"
                style={{
                    background: 'rgba(255,255,255,0.05)',
                    border: '1px solid var(--glass-border)',
                    color: 'var(--text-muted)',
                    padding: '6px',
                    borderRadius: '6px',
                    cursor: 'pointer',
                    display: 'flex',
                    alignItems: 'center',
                    transition: 'all 0.2s'
                }}
            >
                <Download size={14} />
            </button>

            {isOpen && (
                <div style={{
                    position: 'absolute',
                    top: '100%',
                    right: 0,
                    marginTop: '8px',
                    background: 'var(--bg-deep)',
                    border: '1px solid var(--glass-border)',
                    borderRadius: '8px',
                    padding: '8px',
                    minWidth: '160px',
                    boxShadow: '0 10px 25px rgba(0,0,0,0.5)',
                    display: 'flex',
                    flexDirection: 'column',
                    gap: '4px'
                }}>
                    <button
                        onClick={() => exportToExcel('xlsx')}
                        style={{ display: 'flex', alignItems: 'center', gap: '8px', background: 'transparent', border: 'none', color: 'var(--text-main)', padding: '8px', borderRadius: '4px', cursor: 'pointer', fontSize: '0.8rem', textAlign: 'left' }}
                        onMouseEnter={(e) => e.currentTarget.style.background = 'rgba(255,255,255,0.05)'}
                        onMouseLeave={(e) => e.currentTarget.style.background = 'transparent'}
                    >
                        <FileSpreadsheet size={14} color="#1D6F42" /> Excel (.xlsx)
                    </button>
                    <button
                        onClick={() => exportToExcel('xls')}
                        style={{ display: 'flex', alignItems: 'center', gap: '8px', background: 'transparent', border: 'none', color: 'var(--text-main)', padding: '8px', borderRadius: '4px', cursor: 'pointer', fontSize: '0.8rem', textAlign: 'left' }}
                        onMouseEnter={(e) => e.currentTarget.style.background = 'rgba(255,255,255,0.05)'}
                        onMouseLeave={(e) => e.currentTarget.style.background = 'transparent'}
                    >
                        <FileSpreadsheet size={14} color="#1D6F42" opacity={0.7} /> Excel 97-2003 (.xls)
                    </button>
                    <button
                        onClick={() => exportToExcel('csv')}
                        style={{ display: 'flex', alignItems: 'center', gap: '8px', background: 'transparent', border: 'none', color: 'var(--text-main)', padding: '8px', borderRadius: '4px', cursor: 'pointer', fontSize: '0.8rem', textAlign: 'left' }}
                        onMouseEnter={(e) => e.currentTarget.style.background = 'rgba(255,255,255,0.05)'}
                        onMouseLeave={(e) => e.currentTarget.style.background = 'transparent'}
                    >
                        <FileText size={14} color="var(--primary-gold)" /> CSV (.csv)
                    </button>
                    <button
                        onClick={exportToPDF}
                        style={{ display: 'flex', alignItems: 'center', gap: '8px', background: 'transparent', border: 'none', color: 'var(--text-main)', padding: '8px', borderRadius: '4px', cursor: 'pointer', fontSize: '0.8rem', textAlign: 'left' }}
                        onMouseEnter={(e) => e.currentTarget.style.background = 'rgba(255,255,255,0.05)'}
                        onMouseLeave={(e) => e.currentTarget.style.background = 'transparent'}
                    >
                        <FileDown size={14} color="#E4405F" /> PDF Document (.pdf)
                    </button>
                </div>
            )}
        </div>
    );
};

export default ExportMenu;
