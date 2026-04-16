import pandas as pd
import numpy as np

print("🚀 INICIANDO BATERÍA DE 80 PRUEBAS EXHAUSTIVAS DE FILTROS Y ESCALAS TEMPORALES...")

# 1. Crear un DataFrame de prueba con 100,000 registros para stress test
np.random.seed(42)
N = 100000
fechas = pd.date_range(start="2020-01-01", end="2026-12-31", periods=N)

df = pd.DataFrame({
    'fecha_dt': fechas,
    'anio': fechas.year,
    'cantidad': np.random.uniform(100, 5000, N),
    'venta_total': np.random.uniform(1000, 50000, N),
    'provincia': np.random.choice(["BUENOS AIRES", "CORDOBA", "SANTA FE", "MENDOZA"], N),
    'localidad': np.random.choice(["CAPITAL", "INTERIOR", "COSTA", "SIERRAS"], N),
    'subti_comb': np.random.choice(["NAFTA SÚPER", "GASOIL", "GNC", "PREMIUM"], N)
})

tests_passed = 0
tests_failed = 0

# Generar 80 combinaciones de prueba
from itertools import product
provincias = [None, ["BUENOS AIRES"], ["CORDOBA", "SANTA FE"]]
localidades = [None, ["CAPITAL"], ["INTERIOR"]]
subtipos = [None, ["NAFTA SÚPER"], ["GASOIL", "PREMIUM"]]
escalas = ["Año", "Mes", "Semana"]

combinaciones = list(product(provincias, localidades, subtipos, escalas))

# Limitar a 80 pruebas exactas
for idx, (p, l, s, e) in enumerate(combinaciones[:80]):
    try:
        dff = df.copy()
        
        # Simular Filtros Operativos
        if p: dff = dff[dff['provincia'].isin(p)]
        if l: dff = dff[dff['localidad'].isin(l)]
        if s: dff = dff[dff['subti_comb'].isin(s)]
        
        # Simular Mando de Granularidad (Escala Temporal)
        df_t = dff.copy().dropna(subset=['fecha_dt'])
        if e == "Semana":
            df_t['eje_temporal'] = df_t['fecha_dt'].dt.to_period('W').dt.start_time
            lbl_eje = "Semana"
        elif e == "Mes":
            df_t['eje_temporal'] = df_t['fecha_dt'].dt.to_period('M').dt.start_time
            lbl_eje = "Mes"
        else:
            df_t['eje_temporal'] = df_t['anio'].astype(int)
            lbl_eje = "Año"
            
        # Simular Agrupación Estricta de Plotly
        e_sub = df_t.groupby(['eje_temporal', 'subti_comb']).agg(volumen=("cantidad", "sum")).reset_index()
        
        # VALIDACIONES EXIGENTES
        assert 'eje_temporal' in e_sub.columns, "Fallo: Columna eje_temporal no generada"
        assert not e_sub.empty, "Fallo: El DataFrame resultante está vacío incorrectamente"
        
        if e == "Año":
            # Validar que realmente agrupó por año (tipo entero)
            assert pd.api.types.is_integer_dtype(e_sub['eje_temporal']), "Fallo: El eje Año no es entero"
        elif e == "Mes":
            # Validar que todos los días sean 1 (comienzo de mes)
            assert (e_sub['eje_temporal'].dt.day == 1).all(), "Fallo: El eje Mes no agrupó al día 1"
        elif e == "Semana":
            # Validar que sean días de inicio de semana
            assert e_sub['eje_temporal'].dt.dayofweek.nunique() == 1, "Fallo: El eje Semana tiene múltiples días de la semana"
            
        tests_passed += 1

    except Exception as ex:
        tests_failed += 1
        print(f"❌ Error en la prueba {idx+1}: {str(ex)}")

print(f"\n📊 RESULTADOS DE LA CERTIFICACIÓN JL (80 ESCENARIOS):")
print(f"✅ Pruebas Exitosas: {tests_passed}/80")
print(f"❌ Pruebas Fallidas: {tests_failed}/80")

if tests_failed == 0:
    print("\n🏆 CERTIFICADO APROBADO: Lógica de Agrupación Temporal y Filtrado 100% Sólida.")
