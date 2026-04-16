import pandas as pd
import hashlib

def get_hash(df):
    df.columns = df.columns.astype(str).str.strip().str.lower()
    for c in ['formulario', 'nnumero', 'codigo', 'nombre']:
        if c not in df.columns: df[c] = "S/D"
    
    if 'fecha' in df.columns:
        df['fecha_dt'] = pd.to_datetime(df['fecha'], errors='coerce', dayfirst=True)
    else:
        df['fecha_dt'] = pd.NaT
        
    return df.apply(lambda r: hashlib.md5(f"{str(r.get('fecha_dt'))[:10]}_{str(r.get('formulario'))}_{str(r.get('nnumero'))}_{str(r.get('codigo'))}_{str(r.get('nombre'))}".encode()).hexdigest(), axis=1)

print("Cargando DF2...")
df2 = pd.read_excel("../SiteCombustible1/VTAS_GLOBALES_sitecombustible2.XLSX", engine='openpyxl')
print("Cargando DF3...")
df3 = pd.read_excel("../SiteCombustible1/VTAS_GLOBALES_sitecombustible3.XLSX", engine='openpyxl')

h2 = get_hash(df2)
h3 = get_hash(df3)

print(f"DF2 Size: {len(df2)}")
print(f"DF3 Size: {len(df3)}")

print(f"DF2 Total Unique Hashes: {h2.nunique()}")
print(f"DF3 Total Unique Hashes: {h3.nunique()}")

print(f"DF2 Missing Dates: {df2.get('fecha', pd.Series([])).isna().sum()}")
print(f"DF3 Missing Dates: {df3.get('fecha', pd.Series([])).isna().sum()}")
