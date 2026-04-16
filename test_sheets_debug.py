import sys
import pandas as pd
import gspread
from google.oauth2.service_account import Credentials
import json

creds_file = "/Users/juanluisgrandi/AI/SiteCombustible1/secret_key.json"
try:
    with open(creds_file) as f:
        info = json.load(f)
    creds = Credentials.from_service_account_info(info, scopes=["https://www.googleapis.com/auth/spreadsheets", "https://www.googleapis.com/auth/drive"])
    client = gspread.authorize(creds)
    sheet = client.open_by_key("1nUklyZe4ZDy4KWyz3yTT67w-gE5ysWjvzx7a0aLSrWc").sheet1
    data = sheet.get_all_records(head=1)
    df = pd.DataFrame(data)
    print("Columns:", list(df.columns))
    print("Total rows:", len(df))
    if not df.empty:
        print("Top 5 'fecha':", df['fecha'].head(5).tolist())
        print("Top 5 'mes':", df.get('mes', pd.Series([])).head(5).tolist())
except Exception as e:
    print("Error:", e)
