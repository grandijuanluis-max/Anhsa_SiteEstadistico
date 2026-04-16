import pandas as pd
import os
import glob
from typing import Optional

class DataLoader:
    def __init__(self, data_root: str = "data"):
        self.data_root = data_root
        self.df = pd.DataFrame()

    def load_historical_data(self) -> pd.DataFrame:
        """Finds and merges all CSV data in the root folder."""
        search_pattern = os.path.join(self.data_root, "*.csv")
        csv_files = glob.glob(search_pattern)
        
        if not csv_files:
            print(f"⚠️ Warning: No CSV files found in {self.data_root}")
            return pd.DataFrame()

        all_dfs = []
        for file in csv_files:
            try:
                # Use engine='python' and sep=None to auto-detect ; vs ,
                df_chunk = pd.read_csv(file, sep=None, engine='python', encoding='utf-8')
                all_dfs.append(df_chunk)
                print(f"✅ Loaded: {os.path.basename(file)} ({len(df_chunk)} rows)")
            except Exception as e:
                print(f"❌ Error loading {file}: {e}")

        if all_dfs:
            self.df = pd.concat(all_dfs, ignore_index=True)
            self._normalize_schema()
            print(f"📊 Total Dataset Ready: {len(self.df)} rows")
        
        return self.df

    def _normalize_schema(self):
        """Standardizes column names and data types for the BI engine."""
        # Convert to snake_case and lowercase
        self.df.columns = [c.lower().replace(" ", "_") for c in self.df.columns]

        # Ensure numeric types
        numeric_map = {
            'cantidad': 0,
            'monto_neto': 0.0,
            'rentabilidad': 0.0,
            'precio_unitario': 0.0
        }
        for col, default in numeric_map.items():
            if col in self.df.columns:
                self.df[col] = pd.to_numeric(self.df[col], errors='coerce').fillna(default)

        # Ensure Date objects
        if 'fecha' in self.df.columns:
            self.df['fecha'] = pd.to_datetime(self.df['fecha'], errors='coerce')
            self.df['anio'] = self.df['fecha'].dt.year
            self.df['mes'] = self.df['fecha'].dt.month

    def get_dataframe(self):
        return self.df

# Simple Singleton
data_loader = DataLoader(os.path.join(os.path.dirname(__file__), "..", "..", "data"))
