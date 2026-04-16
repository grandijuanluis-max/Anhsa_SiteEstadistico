from fastapi import FastAPI, Body
from fastapi.middleware.cors import CORSMiddleware
from typing import Dict, Any, Optional
from app.core.loader import data_loader
from app.services.analytics import analytics_service

app = FastAPI(title="Antonio Herrera BI - Analytical Motor")

# CORS for Frontend access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"]
)

@app.middleware("http")
async def add_cors_headers(request, call_next):
    response = await call_next(request)
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Credentials"] = "true"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS, PUT, DELETE"
    response.headers["Access-Control-Allow-Headers"] = "*"
    return response

@app.on_event("startup")
async def startup_event():
    # Sync data strategy on start
    data_loader.load_all()

@app.get("/")
def read_root():
    return {
        "message": "Antonio Herrera BI - Analytical Motor API",
        "docs": "/docs",
        "health": "/health"
    }

@app.get("/health")
def health():
    return {
        "status": "online",
        "motor": "Antonio Herrera BI v2.0",
        "dataset": {
            "sales_rows": len(data_loader.df_sales),
            "purchase_rows": len(data_loader.df_purchases)
        }
    }

# --- SALES ENDPOINTS ---

@app.post("/api/v1/sales/summary")
def get_sales_summary(payload: Dict[str, Any] = Body(...)):
    return analytics_service.get_sales_summary(payload)

@app.post("/api/v1/sales/ranking/{dimension}")
def get_sales_ranking(dimension: str, measure: str = 'monto_neto', payload: Dict[str, Any] = Body(...)):
    return analytics_service.get_sales_ranking(dimension, measure, payload)

@app.post("/api/v1/sales/series")
def get_sales_series(payload: Dict[str, Any] = Body(...)):
    return analytics_service.get_sales_series(payload)

@app.post("/api/v1/sales/operative")
def get_sales_operative(payload: Dict[str, Any] = Body(...)):
    return analytics_service.get_sales_operative(payload)

# --- PURCHASES ENDPOINTS ---

@app.post("/api/v1/purchases/summary")
def get_purchases_summary(payload: Dict[str, Any] = Body(...)):
    return analytics_service.get_purchases_summary(payload)

@app.post("/api/v1/purchases/ranking/{dimension}")
def get_purchases_ranking(dimension: str, measure: str = 'monto_neto', payload: Dict[str, Any] = Body(...)):
    return analytics_service.get_purchases_ranking(dimension, measure, payload)

@app.post("/api/v1/purchases/series")
def get_purchases_series(payload: Dict[str, Any] = Body(...)):
    return analytics_service.get_purchases_series(payload)

@app.post("/api/v1/purchases/operative")
def get_purchases_operative(payload: Dict[str, Any] = Body(...)):
    return analytics_service.get_purchases_operative(payload)

@app.get("/api/v1/system/filters")
def get_available_filters():
    return analytics_service.get_available_filters()

@app.post("/api/v1/system/refresh")
def refresh_data():
    data_loader.load_all()
    return {"status": "refreshed", "sales_rows": len(data_loader.df_sales)}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
