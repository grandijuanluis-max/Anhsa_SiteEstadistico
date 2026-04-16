import pandas as pd
import gspread
import toml
from google.oauth2.service_account import Credentials
import warnings
warnings.filterwarnings('ignore')

secrets = toml.load("/Users/juanluisgrandi/AI/SiteCombustible1/.streamlit/secrets.toml")

creds = Credentials.from_service_account_info(
    secrets["gsheets_creds"], 
    scopes=["https://www.googleapis.com/auth/spreadsheets", "https://www.googleapis.com/auth/drive"]
)
client = gspread.authorize(creds)
print("Descodificando gspread...")
sheet = client.open_by_key("1nUklyZe4ZDy4KWyz3yTT67w-gE5ysWjvzx7a0aLSrWc").sheet1
data = sheet.get_all_values()
df = pd.DataFrame(data[1:], columns=data[0])
df.columns = df.columns.astype(str).str.strip().str.lower()
df['fecha_str'] = df.get('fecha', '')
df['fecha_dt'] = pd.to_datetime(df['fecha_str'], errors='coerce', dayfirst=True)
df['anio'] = df['fecha_dt'].dt.year.fillna(0).astype(int)

df_2026 = df[df['anio'] == 2026].copy()
df_2026['mes'] = df_2026['fecha_dt'].dt.month

print("=== REPORTE 2026 ===")
print("TOTAL ROWS IN 2026:", len(df_2026))
if len(df_2026) > 0:
    print("\nConteo por Mes (2026):")
    print(df_2026['mes'].value_counts().sort_index())
    print("\nMuestra de fechas crudas en 2026:")
    print(df_2026[['fecha_str', 'fecha_dt']].head(10))

print("\nFechas inválidas (NaT) en df_master:", df['fecha_dt'].isna().sum())
