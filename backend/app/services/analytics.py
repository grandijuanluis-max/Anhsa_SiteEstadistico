import pandas as pd
import numpy as np
import re
from typing import Dict, Any, Optional, List
from app.core.loader import data_loader


class AnalyticsService:
    def _apply_filters(self, df: pd.DataFrame, filters: Optional[Dict[str, Any]] = None) -> pd.DataFrame:
        if df.empty or not filters:
            return df
        
        filtered_df = df.copy()
        
        # Standard Key to Column mapping as per Standard 3.2 / Star Schema
        mapping = {
            'anio': 'anio',
            'mes': 'mes',
            'cliente': 'nombre_cliente',
            'proveedor': 'proveedor_id',
            'rubro': 'rubro',
            'subrubro': 'subrubro',
            'producto': 'descripcion_prod',
            'vendedor': 'vendedor_id',
            'canal': 'canal_id'
        }

        for filter_key, filter_value in filters.items():
            col = mapping.get(filter_key, filter_key)
            if col in filtered_df.columns and filter_value is not None:
                if isinstance(filter_value, list):
                    if filter_value: # Only apply if list has elements
                        # Ensure values in list are strings for consistency with schema
                        vals = [str(v) for v in filter_value]
                        filtered_df = filtered_df[filtered_df[col].astype(str).isin(vals)]
                else:
                    filtered_df = filtered_df[filtered_df[col].astype(str) == str(filter_value)]
                        
        # Text search (extra feature layer)
        if 'search' in filters and filters['search']:
            query = str(filters['search']).lower()
            text_cols = filtered_df.select_dtypes(include=['object']).columns
            mask = filtered_df[text_cols].apply(lambda x: x.str.lower().str.contains(query)).any(axis=1)
            filtered_df = filtered_df[mask]
            
        return filtered_df

    def get_sales_summary(self, filters: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        df = self._apply_filters(data_loader.df_sales, filters)
        
        if df.empty:
            return {"total_sales":0, "total_qty":0, "avg_ticket":0, "margin_pct":0, "prev_total_sales":0, "growth_pct":0}
            
        sales = float(df['monto_neto'].sum())
        qty = int(df['cantidad'].sum())
        margin = float(df['margen_bruto'].sum()) if 'margen_bruto' in df.columns else 0
        
        # PROMPT 2.2 REGULATION: Avg Ticket = SUM(monto_neto) / COUNT(DISTINCT venta_id)
        tickets = df['venta_id'].nunique() if 'venta_id' in df.columns else len(df)
        
        # Calculate Previous Period (YoY) for growth indicator - Refined for Standard 3.2
        prev_filters = filters.copy() if filters else {}
        if 'anio' in prev_filters:
            # Shift all years in the list back by 1
            if isinstance(prev_filters['anio'], list) and prev_filters['anio']:
                prev_filters['anio'] = [y - 1 for y in prev_filters['anio']]
            elif isinstance(prev_filters['anio'], (int, float)):
                prev_filters['anio'] = prev_filters['anio'] - 1
            
            df_prev = self._apply_filters(data_loader.df_sales, prev_filters)
            prev_sales = float(df_prev['monto_neto'].sum()) if not df_prev.empty else 0
        else:
            prev_sales = 0

        return {
            "total_sales": sales,
            "total_qty": qty,
            "avg_ticket": sales / tickets if tickets > 0 else 0,
            "margin_pct": (margin / sales * 100) if sales > 0 else 0,
            "operations": tickets,
            "prev_total_sales": prev_sales,
            "growth_pct": ((sales - prev_sales) / prev_sales * 100) if prev_sales > 0 else 0
        }

    def get_sales_ranking(self, dimension: str, measure: str = 'monto_neto', filters: Optional[Dict[str, Any]] = None, ascending: bool = False) -> List[Dict[str, Any]]:
        df = self._apply_filters(data_loader.df_sales, filters)
        if df.empty or dimension not in df.columns:
            return []
            
        if measure == 'rentab':
            # Rentab = (margen_bruto / monto_neto) * 100
            ranking = df.groupby(dimension).agg({
                'monto_neto': 'sum',
                'margen_bruto': 'sum'
            })
            ranking['value'] = (ranking['margen_bruto'] / ranking['monto_neto'] * 100).fillna(0)
            ranking = ranking.sort_values('value', ascending=ascending).head(10)
        elif measure.startswith('nunique_'):
            # Unique counts (e.g., unique clients per vendor)
            target_col = measure.replace('nunique_', '')
            if target_col == 'cliente': target_col = 'nombre_cliente'
            
            ranking = df.groupby(dimension)[target_col].nunique().sort_values(ascending=ascending).head(10)
            return [{"label": str(k), "value": int(v)} for k, v in ranking.items()]
        elif measure.endswith('_growth'):
            # Growth YoY for the specific dimension
            base_meas = measure.replace('_growth', '')
            
            # Current period ranking
            curr_ranking = df.groupby(dimension)[base_meas].sum()
            
            # Previous period ranking
            prev_filters = filters.copy() if filters else {}
            if 'anio' in prev_filters:
                if isinstance(prev_filters['anio'], list):
                    prev_filters['anio'] = [y - 1 for y in prev_filters['anio']]
                else:
                    prev_filters['anio'] = prev_filters['anio'] - 1
            
            df_prev = self._apply_filters(data_loader.df_sales, prev_filters)
            if not df_prev.empty:
                prev_ranking = df_prev.groupby(dimension)[base_meas].sum()
                # Join and calculate %
                growth = ((curr_ranking - prev_ranking) / prev_ranking * 100).fillna(0).replace([float('inf')], 100)
                ranking = growth.sort_values(ascending=ascending).head(10)
            else:
                ranking = curr_ranking.apply(lambda x: 100.0).sort_values(ascending=ascending).head(10)
        else:
            # Standard measures: monto_neto, cantidad, etc.
            agg_col = measure if measure in df.columns else 'monto_neto'
            ranking = df.groupby(dimension)[agg_col].sum().sort_values(ascending=ascending).head(10)
            
        return [{"label": str(k), "value": float(v) if measure != 'rentab' else round(float(v), 2)} for k, v in (ranking['value'] if measure == 'rentab' else ranking).items()]

    def get_sales_series(self, filters: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        df = self._apply_filters(data_loader.df_sales, filters)
        if df.empty:
            return []
        
        # Aggregate by Year and Month
        series = df.groupby(['anio', 'mes'])['monto_neto'].sum().reset_index()
        series = series.sort_values(['anio', 'mes'])
        series['label'] = series.apply(lambda x: f"{int(x['mes']):02d}/{int(x['anio'])}", axis=1)
        
        return series.rename(columns={'monto_neto': 'value'})[['label', 'value']].to_dict('records')

    def get_sales_operative(self, filters: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        df = self._apply_filters(data_loader.df_sales, filters)
        if df.empty:
            return []
        
        # Ensure dates are strings for JSON compliance
        res_df = df.sort_values('fecha', ascending=False).head(100).copy()
        if 'fecha' in res_df.columns:
            res_df['fecha'] = res_df['fecha'].astype(str)
        
        # Final safety cleanup for JSON compliance
        return res_df.replace([float('inf'), float('-inf')], 0.0).fillna(0.0).to_dict('records')

    # --- PURCHASES ANALYTICS ---

    def get_purchases_summary(self, filters: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        df = self._apply_filters(data_loader.df_purchases, filters)
        
        if df.empty:
            return {"total_spend": 0, "total_qty": 0, "cost_variance": 0, "supplier_count": 0}
            
        spend = float(df['monto_neto'].sum()) if 'monto_neto' in df.columns else 0
        qty = int(df['cantidad'].sum()) if 'cantidad' in df.columns else 0
        suppliers = df['proveedor_id'].nunique() if 'proveedor_id' in df.columns else 0
        
        return {
            "total_spend": spend,
            "total_qty": qty,
            "supplier_count": suppliers,
            "cost_variance": 0 # Placeholder for advanced cost variance logic
        }

    def get_purchases_ranking(self, dimension: str, measure: str = 'monto_neto', filters: Optional[Dict[str, Any]] = None, ascending: bool = False) -> List[Dict[str, Any]]:
        df = self._apply_filters(data_loader.df_purchases, filters)
        if df.empty or dimension not in df.columns:
            return []
            
        if measure.startswith('nunique_'):
            target_col = measure.replace('nunique_', '')
            if target_col == 'cliente': target_col = 'nombre_cliente'
            ranking = df.groupby(dimension)[target_col].nunique().sort_values(ascending=ascending).head(10)
            return [{"label": str(k), "value": int(v)} for k, v in ranking.items()]
        
        agg_col = measure if measure in df.columns else 'monto_neto'
        ranking = df.groupby(dimension)[agg_col].sum().sort_values(ascending=ascending).head(10)
        return [{"label": str(k), "value": float(v)} for k, v in ranking.items()]

    def get_purchases_series(self, filters: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        df = self._apply_filters(data_loader.df_purchases, filters)
        if df.empty:
            return []
        
        # Aggregate by Year and Month
        series = df.groupby(['anio', 'mes'])['monto_neto'].sum().reset_index()
        series = series.sort_values(['anio', 'mes'])
        series['label'] = series.apply(lambda x: f"{int(x['mes']):02d}/{int(x['anio'])}", axis=1)
        
        return series.rename(columns={'monto_neto': 'value'})[['label', 'value']].to_dict('records')

    def get_purchases_operative(self, filters: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        df = self._apply_filters(data_loader.df_purchases, filters)
        if df.empty:
            return []
        
        # Ensure dates are strings for JSON compliance
        res_df = df.sort_values('fecha', ascending=False).head(100).copy()
        if 'fecha' in res_df.columns:
            res_df['fecha'] = res_df['fecha'].astype(str)
            
        return res_df.replace([float('inf'), float('-inf')], 0.0).fillna(0.0).to_dict('records')

    def get_available_filters(self) -> Dict[str, Any]:
        """Dynamically detects available filter options from current dataset."""
        df = data_loader.df_sales
        if df.empty:
            return {"anio": [], "mes": [], "cliente": [], "rubro": [], "vendedor": []}
        
        # PROMPT 2.2 COMPLIANCE: Absolute type safety for sorted()
        # Years: only integers
        anio_vals = pd.to_numeric(df['anio'], errors='coerce').dropna().unique()
        anios = sorted([int(v) for v in anio_vals if np.isfinite(v)], reverse=True)
        
        # Months: static for now for reliability
        meses = [{"label": m['label'], "value": m['value']} for m in [
            {"label": "Enero", "value": 1}, {"label": "Febrero", "value": 2},
            {"label": "Marzo", "value": 3}, {"label": "Abril", "value": 4},
            {"label": "Mayo", "value": 5}, {"label": "Junio", "value": 6},
            {"label": "Julio", "value": 7}, {"label": "Agosto", "value": 8},
            {"label": "Septiembre", "value": 9}, {"label": "Octubre", "value": 10},
            {"label": "Noviembre", "value": 11}, {"label": "Diciembre", "value": 12}
        ]]

        # Categorical: force string and filter out placeholders
        def get_safe_uniques(col_name):
            if col_name not in df.columns: return []
            vals = [str(v) for v in df[col_name].unique() if pd.notnull(v)]
            bad_vals = ["N/A", "nan", "0.0", "0", "None", ""]
            return sorted([v for v in vals if v not in bad_vals])

        rubros = get_safe_uniques('rubro')
        vendedores = get_safe_uniques('vendedor_nombre')
        clientes = get_safe_uniques('nombre_cliente')[:100]
        
        return {
            "anio": [{"label": str(y), "value": y} for y in anios],
            "mes": meses,
            "rubro": [{"label": r, "value": r} for r in rubros],
            "cliente": [{"label": c, "value": c} for c in clientes],
            "vendedor": [{"label": v, "value": v} for v in vendedores]
        }


analytics_service = AnalyticsService()
