import pandas as pd
import numpy as np
import os
import glob
from typing import Dict, Optional

class DataLoader:
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(DataLoader, cls).__new__(cls)
            cls._instance.df_sales = pd.DataFrame()
            cls._instance.df_purchases = pd.DataFrame()
            cls._instance.data_path = os.path.join(os.getcwd(), "data")
        return cls._instance

    def load_all(self):
        """Loads and normalizes all data from the data directory and project root."""
        print("🚀 Analytical Motor: Synchronizing Data Strategy...")
        
        # Check for production CSV in root first
        root_csv = os.path.join(os.getcwd(), "..", "informe_para_prov_sin_marca.csv")
        if os.path.exists(root_csv):
            self._load_production_csv(root_csv)
        else:
            self._load_sales()
            self._load_purchases()
            
        # PROMPT 2.2 COMPLIANCE: Ensure all data is JSON serializable (no inf/nan)
        for attr in ['df_sales', 'df_purchases']:
            df = getattr(self, attr)
            if not df.empty:
                # Replace infinity aggressively (inplace to save memory)
                df.replace([np.inf, -np.inf], 0.0, inplace=True)
                
                # Targeted fillna
                numeric_cols = df.select_dtypes(include=[np.number]).columns
                if len(numeric_cols) > 0:
                    df[numeric_cols] = df[numeric_cols].fillna(0.0)
                
                object_cols = df.select_dtypes(include=['object']).columns
                if len(object_cols) > 0:
                    df[object_cols] = df[object_cols].fillna("N/A")
                setattr(self, attr, df)

        print(f"✅ Data Ready: {len(self.df_sales)} Sales Rows, {len(self.df_purchases)} Purchase Rows")

    def _load_production_csv(self, file_path: str):
        """Specially tailored loader for the large production CSV dump."""
        print(f"📂 Loading Production Data: {os.path.basename(file_path)}")
        try:
            # We will read with header=0 now, since files have headers
            df = pd.read_csv(
                file_path, 
                sep=';', 
                header=0, 
                encoding='latin1',
                dtype=str # read all as str to clean safely
            )
            
            # Sanitize column names
            df.columns = [str(c).lower().strip() for c in df.columns]
            
            # Map exact columns to standard derivations expected by the frontend and analytics
            if 'precio' in df.columns:
                df['monto_neto'] = df['precio']
            elif 'monto' in df.columns:
                df['monto_neto'] = df['monto']
                
            if 'detalle' in df.columns:
                df['descripcion_prod'] = df['detalle']
                
            if 'nombre' in df.columns:
                df['nombre_cliente'] = df['nombre']
                
            if 'localidad' in df.columns:
                df['ciudad'] = df['localidad']
                
            if 'nnumero' in df.columns:
                df['venta_id'] = df['nnumero']
                
            if 'ult_provee' in df.columns:
                df['nombre_proveedor'] = df['ult_provee']
                df['proveedor_id'] = df['ult_provee']
            elif 'proveedor' in df.columns:
                df['nombre_proveedor'] = df['proveedor']
                df['proveedor_id'] = df['proveedor']
                
            if 'canal' in df.columns:
                df['canal_id'] = df['canal']
                
            if 'cod_bande' in df.columns:
                df['vendedor_id'] = df['cod_bande']
                df['vendedor_nombre'] = df['cod_bande']
            elif 'cod_vende' in df.columns:
                df['vendedor_id'] = df['cod_vende']
                
            if 'vendedor' in df.columns:
                df['vendedor_nombre'] = df['vendedor']
                if 'vendedor_id' not in df.columns:
                    df['vendedor_id'] = df['vendedor']
            
            # Data Cleaning for the specific production format
            def clean_numeric(val):
                if not isinstance(val, str) or pd.isna(val): return 0.0
                val = val.strip().replace(' ', '')
                if not val: return 0.0
                try:
                    if ',' in val:
                        val = val.replace('.', '').replace(',', '.')
                    return float(val)
                except:
                    return 0.0

            for col in ['cantidad', 'monto_neto', 'margen_pct', 'costo_total', 'precio', 'monto', 'rentab']:
                if col in df.columns:
                    df[col] = df[col].apply(clean_numeric)

            # Manual Margen Bruto calculation
            if 'rentab' in df.columns and 'margen_bruto' not in df.columns:
                df['margen_bruto'] = df['monto_neto'] * df['rentab']
            elif 'margen_pct' in df.columns and 'margen_bruto' not in df.columns:
                df['margen_bruto'] = df['monto_neto'] * df['margen_pct']
                
            if 'fecha' in df.columns:
                df['fecha'] = pd.to_datetime(df['fecha'], dayfirst=True, errors='coerce')
                df = df.dropna(subset=['fecha'])
                df['anio'] = df['fecha'].dt.year
                df['mes'] = df['fecha'].dt.month
            
            self.df_sales = df
            self.df_purchases = df # Avoid .copy() to save 50% RAM on free tier
            
            print(f"✅ Production Load Success: {len(df)} rows")
        except Exception as e:
            print(f"❌ Critical Error loading Production CSV: {e}")
            self._load_sales()
            self._load_purchases()

    def _load_sales(self):
        sales_files = glob.glob(os.path.join(self.data_path, "*ventas*.csv"))
        if not sales_files:
            print("⚠️ No Sales data found.")
            return

        dfs = []
        for f in sales_files:
            try:
                # Basic normalization during load
                df = pd.read_csv(f, sep=None, engine='python', encoding='utf-8-sig')
                dfs.append(df)
            except Exception as e:
                print(f"❌ Error loading {f}: {e}")
        
        if dfs:
            self.df_sales = pd.concat(dfs, ignore_index=True)
            self._normalize_sales_schema()

    def _load_purchases(self):
        purchase_files = glob.glob(os.path.join(self.data_path, "*compras*.csv"))
        if not purchase_files:
            print("⚠️ No Purchase data found.")
            return

        dfs = []
        for f in purchase_files:
            try:
                df = pd.read_csv(f, sep=None, engine='python', encoding='utf-8-sig')
                dfs.append(df)
            except Exception as e:
                print(f"❌ Error loading {f}: {e}")
        
        if dfs:
            self.df_purchases = pd.concat(dfs, ignore_index=True)
            self._normalize_purchases_schema()

    def _normalize_sales_schema(self):
        """Aligns raw CSV data to the FACT_VENTAS logical model."""
        if self.df_sales.empty:
            return

        # Ensure numeric types
        cols_to_numeric = ['monto_neto', 'cantidad', 'costo_total', 'margen_bruto']
        for col in cols_to_numeric:
            if col in self.df_sales.columns:
                self.df_sales[col] = pd.to_numeric(self.df_sales[col], errors='coerce').fillna(0)

        # Ensure date type
        if 'fecha' in self.df_sales.columns:
            self.df_sales['fecha'] = pd.to_datetime(self.df_sales['fecha'], errors='coerce')
            self.df_sales = self.df_sales.dropna(subset=['fecha'])
            self.df_sales['anio'] = self.df_sales['fecha'].dt.year
            self.df_sales['mes'] = self.df_sales['fecha'].dt.month
            
        # Ensure dimensions exist (fill with 'N/A' if missing)
        dims = ['cliente_id', 'nombre_cliente', 'producto_id', 'descripcion_prod', 'vendedor_id', 'canal_id', 'rubro', 'subrubro', 'proveedor_id']
        for dim in dims:
            if dim not in self.df_sales.columns:
                self.df_sales[dim] = "N/A"
            else:
                self.df_sales[dim] = self.df_sales[dim].astype(str).fillna("N/A")

    def _normalize_purchases_schema(self):
        """Aligns raw CSV data to the FACT_COMPRAS logical model."""
        if self.df_purchases.empty:
            return

        # Ensure numeric types
        cols_to_numeric = ['monto_neto', 'cantidad']
        for col in cols_to_numeric:
            if col in self.df_purchases.columns:
                self.df_purchases[col] = pd.to_numeric(self.df_purchases[col], errors='coerce').fillna(0)

        # Ensure date type
        if 'fecha' in self.df_purchases.columns:
            self.df_purchases['fecha'] = pd.to_datetime(self.df_purchases['fecha'], errors='coerce')
            self.df_purchases = self.df_purchases.dropna(subset=['fecha'])
            self.df_purchases['anio'] = self.df_purchases['fecha'].dt.year
            self.df_purchases['mes'] = self.df_purchases['fecha'].dt.month
            
        # Ensure dimensions exist
        dims = ['proveedor_id', 'nombre_proveedor', 'producto_id', 'descripcion_prod', 'rubro', 'subrubro']
        for dim in dims:
            if dim not in self.df_purchases.columns:
                self.df_purchases[dim] = "N/A"
            else:
                self.df_purchases[dim] = self.df_purchases[dim].astype(str).fillna("N/A")

# Singleton initialization
data_loader = DataLoader()
