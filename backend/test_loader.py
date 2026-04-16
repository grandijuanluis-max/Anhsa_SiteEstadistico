import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), 'app')))

from app.core.loader import data_loader

def test():
    data_loader.load_all()
    df = data_loader.df_sales
    print("Total rows:", len(df))
    if not df.empty:
        print("Columns:", list(df.columns))
        print("Total Monto Neto:", df['monto_neto'].sum() if 'monto_neto' in df.columns else 'MISSING')
        print("Total Cantidad:", df['cantidad'].sum() if 'cantidad' in df.columns else 'MISSING')
        
if __name__ == '__main__':
    test()
