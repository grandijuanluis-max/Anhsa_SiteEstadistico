# MASTER PROMPT: Construcción de Backend Analítico para Dashboards Empresariales

Este documento es una especificación técnica de alto detalle diseñada para ser utilizada como instrucción base (Meta-Prompt) para replicar el sistema de backend de BI desarrollado para ANHSA en cualquier otro entorno corporativo.

---

## 1. Stack Tecnológico y Arquitectura

**Objetivo:** Crear un Motor Analítico asíncrono y modular.

### Requisitos:
- **Lenguaje:** Python 3.9+.
- **Framework Web:** FastAPI (para alto rendimiento y documentación automática Swagger/OpenAPI).
- **Procesamiento de Datos:** Pandas (vectorización) y NumPy.
- **Servidor:** Uvicorn.
- **Estructura de Carpetas:**
  - `/app/main.py`: Punto de entrada y definición de rutas.
  - `/app/core/loader.py`: Singleton encargado de la carga y persistencia en memoria de los DataFrames.
  - `/app/services/analytics.py`: Lógica pura de cálculo, filtrado y agregación.
  - `/data/`: Directorio para almacenamiento de fuentes CSV/JSON.

---

## 2. Especificación de la Capa de Datos (Data Loader)

El sistema debe ser capaz de procesar archivos de transacciones reales con las siguientes características:

- **Soporte CSV:** Carga mediante `pd.read_csv` con manejo de codificación `latin-1`, separador `;` y detección automática de tipos.
- **Conversión de Formatos Propietarios:** Lógica para transformar archivos de Apple Numbers o Excel a estructuras planas consumibles.
- **Normalización Automática:**
  - Limpieza de nombres de columnas (pasar a minúsculas, quitar espacios).
  - Conversión de tipos: Fechas a `datetime`, Montos a `float`, Cantidades a `int`.
- **Estrategia de Carga:** Cargar todo el dataset en memoria al iniciar (`startup_event`) para respuestas instantáneas.

---

## 3. Especificación de Servicios Analíticos

Implementar funciones vectorizadas para evitar bucles `for`:

- **Filtrado Dinámico:** Una función que reciba un diccionario de filtros (ej: `{'vendedor': 'Perez', 'mes': 5}`) y devuelva el DataFrame segmentado.
- **Agregaciones Multi-Dimensión:** Endpoints que acepten una dimensión (ej: `rubro`) y una medida (ej: `monto_neto`) para devolver el Top N ordenado.
- **Series Temporales:** Agregación por `año/mes` para gráficos de evolución.
- **Resumen Ejecutivo (KPIs):** Cálculo de totales globales: Facturación Total, Unidades, Cantidad de Clientes, Promedio de Venta.

---

## 4. Endpoints de API (Contrato)

Definir los siguientes métodos POST (para permitir payloads complejos):

1. `POST /api/v1/sales/summary`: Resumen de KPIs según filtros.
2. `POST /api/v1/sales/ranking/{dimension}`: Top de la dimensión solicitada.
3. `POST /api/v1/sales/series`: Datos para evolución temporal.
4. `POST /api/v1/sales/operative`: Datos granulares para tablas con scroll.
5. `GET /api/v1/system/filters`: Listado de valores únicos de todas las columnas para los selectores del frontend.
6. `POST /api/v1/system/refresh`: Gatillo para forzar la re-lectura de los archivos de origen sin reiniciar el proceso.

---

## 5. Lógica del Agente de Consultas y Buscador

El prompt debe incluir la capacidad de:
- **Búsqueda Semántica/Fuzzy:** Implementar búsqueda incremental sobre el dataset para responder preguntas tipo "¿Cuánto le vendí al cliente X?".
- **Integración Audio/Texto:** El backend debe estar preparado para recibir el texto transcrito del frontend y ejecutar filtros automáticos basados en palabras clave (keywords).

---

## 6. Configuración de Entorno (Replicabilidad)

- **CORS:** Habilitar `CORSMiddleware` para permitir cualquier origen en desarrollo (`allow_origins=["*"]`).
- **Health Check:** Endpoint `/health` que devuelva el conteo de filas cargadas para validar la integridad del dataset.

---
**Instrucción Final para la IA:** "Utilizando esta arquitectura, construye un backend en FastAPI que lea un archivo llamado `ventas.csv`, procese las columnas de fecha, cliente y monto, y exponga endpoints para un dashboard ejecutivo, analítico y operativo."
