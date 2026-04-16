import pandas as pd
import gspread
import toml
from google.oauth2.service_account import Credentials
import warnings
warnings.filterwarnings('ignore')

secrets = toml.load("../SiteCombustible1/.streamlit/secrets.toml")

creds = Credentials.from_service_account_info(
    secrets["gsheets_creds"], 
    scopes=["https://www.googleapis.com/auth/spreadsheets", "https://www.googleapis.com/auth/drive"]
)
client = gspread.authorize(creds)
sheet = client.open_by_key("1nUklyZe4Z শারীরিক").sheet1
data = sheet.get_all_values()
df = pd.DataFrame(data[1:], columns=data[0])
df.columns = df.columns.astype(str).str.strip().str.lower()
df['fecha_str'] = df.get('fecha', '')
df['fecha_dt'] = pd.to_datetime(df['fecha_str'], errors='coerce', dayfirst=True)
df['anio'] = df['fecha_dt'].dt.year.fillna(0).astype(int)

df_2026 = df[df['anio'] == 2026].copy()
if not df_2026.empty:
    df_2026['mes'] = df_2026['fecha_dt'].dt.month
    print("✅ DATOS 2026:")
    print(df_2026['mes'].value_counts().sort_index())
else:
    print("❌ NO HAY DATOS PARA 2026.")

print("\nDISTRIBUCION POR AÑOS:")
print(df['anio'].value_counts().sort_index())
print("\nFECHAS CON ERRORES(NaT):", df['fecha_dt'].isna().sum())
