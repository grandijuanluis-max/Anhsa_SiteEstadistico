export type ChartType = 'bar' | 'line' | 'pie';

export interface Dimension {
    id: string;
    label: string;
    field: string;
}

export interface Measure {
    id: string;
    label: string;
    field: string;
}

export interface ChartConfig {
    type: ChartType;
    xAxis?: Dimension;
    yAxis?: Measure;
}

export interface DynamicChartData {
    label: string;
    value: number;
    [key: string]: any;
}
