import streamlit as st
import pandas as pd
import hashlib

import sys
sys.path.append("/Users/juanluisgrandi/AI/SiteCombustible1")
try:
    from app_sitecombustible import get_gsheet_client, load_data, normalize_id_col
    
    print("Fetching data from Google Sheets via load_data()...")
    df = load_data()
    print(f"Total rows fetched: {len(df)}")
    
    # Filter for nnumero == '1000019524'
    df_filtered = df[df['nnumero'].astype(str).str.contains('1000019524', na=False)]
    print(f"\nRows found for nnumero 1000019524: {len(df_filtered)}")
    
    pd.set_option('display.max_columns', None)
    pd.set_option('display.width', 1000)
    
    if not df_filtered.empty:
        for idx, row in df_filtered.iterrows():
            f_dt = str(row.get('fecha_dt'))[:10]
            form = normalize_id_col(row.get('formulario'))
            nnum = normalize_id_col(row.get('nnumero'))
            cod = normalize_id_col(row.get('codigo'))
            nom = normalize_id_col(row.get('nombre'))
            
            # The raw string before hash
            raw_str = f"{f_dt}_{form}_{nnum}_{cod}_{nom}"
            computed_hash = hashlib.md5(raw_str.encode()).hexdigest()
            
            print(f"Row {idx}:")
            print(f"  ID Unique in Sheet: {row.get('id_unique')}")
            print(f"  Computed Hash:      {computed_hash}")
            print(f"  Raw String:         '{raw_str}'")
            print(f"  Cols: fecha_dt='{row.get('fecha_dt')}', form='{row.get('formulario')}', num='{row.get('nnumero')}', cod='{row.get('codigo')}', nom='{row.get('nombre')}', cant='{row.get('cantidad')}'")
            print("-" * 50)
            
except Exception as e:
    import traceback
    traceback.print_exc()
