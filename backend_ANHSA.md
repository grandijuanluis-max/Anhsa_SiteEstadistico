# Evolución Técnica del Backend: ANHSA BI

Este documento detalla el proceso de ingeniería y las decisiones arquitectónicas tomadas para la construcción del backend del portal de inteligencia de negocios de ANHSA. Describe desde la visión inicial hasta las capacidades analíticas avanzadas implementadas.

---

## 1. Concepción y Arquitectura del Motor Analítico

El requerimiento original para el backend de ANHSA se centró en la creación de un **Motor Analítico de Alto Rendimiento** capaz de procesar volúmenes significativos de datos transaccionales. Se optó por una arquitectura basada en **FastAPI**, seleccionada por su asincronía nativa, validación de datos mediante Pydantic y capacidad para servir APIs de alto rendimiento.

### Pilares del Pedido Inicial:
- **Estructura Modular:** Se solicitó la separación clara entre la capa de API (Endpoints), la lógica de negocio (Servicios Analíticos) y la persistencia de datos (Capa de Carga).
- **Consumo de Datos Planos:** El sistema debía ser agnóstico a bases de datos relacionales complejas en su fase inicial, priorizando la velocidad de lectura desde archivos de datos empresariales.
- **Interoperabilidad:** Implementación de políticas CORS estrictas para permitir la comunicación fluida con el ecosistema de frontend.

---

## 2. Origen y Transformación de Datos

Uno de los desafíos técnicos más relevantes fue la consolidación de fuentes de datos heterogéneas. El backend fue diseñado para transformar datos crudos de gestión en insights accionables.

### Gestión de Orígenes:
- **Procesamiento de Archivos Voluminosos:** Se implementó una lógica de carga capaz de manejar archivos CSV de gran escala (como el `informe_para_prov_sin_marca.csv`), utilizando `Pandas` para la vectorización de datos. El pedido incluyó el manejo de codificaciones específicas (`latin-1`) y separadores personalizados para asegurar la integridad de la información comercial.
- **Consolidación de 'Numbers' a Web:** Se orquestó un proceso de conversión para que archivos provenientes de hojas de cálculo de Apple Numbers (`CONSULTAS CLIENTES.numbers`) fueran parseados e integrados en el flujo de datos JSON consumible por la web.
- **Normalización de Campos:** El backend realiza una limpieza en tiempo real de campos críticos como Fechas, Montos Netos y Cantidades, asegurando que la visualización en el dashboard sea precisa.

---

## 3. Funcionalidades Analíticas Solicitadas

A medida que el proyecto evolucionó, el backend integró capacidades que transformaron la simple lectura de datos en una herramienta de consulta inteligente.

### Hitos de Implementación:
- **Sistema de Filtrado Dinámico:** Se construyó un servicio capaz de generar listados únicos de dimensiones (Vendedores, Provincias, Rubros, Clientes) para poblar los controles del frontend, permitiendo dril-down multi-variable.
- **Agente de Consultas con Procesamiento de Lenguaje:** Se integró un componente de búsqueda inteligente que permite al usuario interrogar a la base de datos mediante texto o voz, traduciendo consultas humanas en búsquedas de datos estructurados.
- **Motor de Rankings y Series Temporales:** Desarrollo de endpoints especializados para generar rankings por dimensiones (Top Clientes, Top Artículos) y análisis de evolución temporal, fundamentales para la toma de decisiones.
- **Mecanismo de Sincronización (Refresh):** Implementación de una funcionalidad de "Hot Reload" de datos, permitiendo que el backend vuelva a escanear los archivos de origen y actualice el estado del motor sin necesidad de reiniciar el servicio.

---

## 4. Seguridad y Robustez

El backend fue configurado para operar en entornos locales y de servidor, con un enfoque en la observabilidad y salud del sistema.

- **Endpoint de Salud (Health Check):** Permite monitorear el estado del motor y el volumen de registros cargados en cada sesión.
- **Formatos de Respuesta Profesionales:** Todas las respuestas de la API están estandarizadas para facilitar la exportación de datos a formatos empresariales como Excel y PDF desde el frontend.

---
*Documento preparado exclusivamente para la gestión técnica de ANHSA.*
