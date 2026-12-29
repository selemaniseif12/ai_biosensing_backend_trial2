from dotenv import load_dotenv
load_dotenv()

import os
import logging.config
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
import uvicorn

from app.core.logging_config import LOGGING_CONFIG
from app.database import Base, engine, SessionLocal, init_db

# Seeders
from app.seed.store_seed import seed_store_products

# Models (needed for init_db)
from app.models.students import Student
from app.models.team_model import Team
from app.models.consultations import Consultation
from app.models.course import Course
from app.models.course_module import CourseModule
from app.models.course_content import CourseContent
from app.models.enrollment import Enrollment
from app.models.activity import Activity
from app.models.products import Product
from app.models.cart_item import CartItem
from app.models.receipt import Receipt
from app.models.document import Document
from app.models.consulting_model import ConsultingRequestModel
from app.models.token_model import TokenModel
from app.models.service_model import Service
from app.models.user import User

# Routers (PUBLIC + USER)
from app.routers.home_router import router as home_router
from app.routers.profile_router import router as profile_router

# Marketplace Routers
from app.routers import payments
from app.routers.stripe_router import router as stripe_router
from app.routers.cart_router import router as cart_router
from app.routers.store_router import router as store_router
from app.routers.payment_webhook import router as payment_webhook_router
from app.routers.webhook import router as stripe_webhook_router
from app.routers.checkout_router import router as checkout_router

# Auth
from app.routers.auth import router as auth_router

# Consulting (ACTIVE)
from app.routers.consultations import router as consultations_router
from app.routers.consulting_router import router as consulting_router

# Admin schedule (ACTIVE)
from app.routers.consultation_schedule_router import router as consultation_schedule_router

# Token admin (ACTIVE)
from app.routers.token_admin import router as token_admin_router
from app.routers.admin_system_router import router as admin_system_router

# Receipts (ACTIVE)
from app.routers.receipts_router import init_receipts

# Payments router (ACTIVE)
from app.routers.payments_router import router as payments_router

# Documentation router (Neon-based, ACTIVE)
from app.routers.docs import router as docs_router

# Virus list router (ACTIVE)
from app.routers.virus_list import router as virus_list_router

# ML Routers (ACTIVE)
from app.routers.sensor_live_drift import router as sensor_live_drift_router
from app.routers.ml_training_router import router as ml_training_router
from app.routers.sensor_devices_router import router as sensor_devices_router

# Recovered V2/V6 classification and comparison routers
from app.routers.ml_multiclassify_router import router as ml_multiclassify_router
from app.routers.compare_router import router as compare_router
#Government
from app.routers.government import router as government_router



@asynccontextmanager
async def lifespan(app: FastAPI):
    yield


app = FastAPI(
    title="AI Biosensing API",
    version="1.0.0",
    description="Copyright © 2026 Piezo Pico to Femtotechnology Sensors Inc.",
    lifespan=lifespan
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://ai-biosensing-frontend-v2.vercel.app",
        "https://api.piezo-sensors.com",
        "http://localhost",
        "http://localhost:3000",
        "http://127.0.0.1",
        "http://127.0.0.1:3000"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Startup
@app.on_event("startup")
async def startup_event():
    logging.config.dictConfig(LOGGING_CONFIG)
    init_db()

    db = SessionLocal()
    seed_store_products(db)
    db.close()


# ---------------------------
# STATIC FILES
# ---------------------------

os.makedirs("static/slides", exist_ok=True)
app.mount("/static", StaticFiles(directory="./static"), name="static")


# ---------------------------
# ACTIVE ROUTERS
# ---------------------------

# Auth
app.include_router(auth_router, tags=["Auth"])

# Public
app.include_router(home_router, tags=["Home"])
app.include_router(profile_router, prefix="/app", tags=["Profile"])
app.include_router(docs_router, tags=["Documents"])

# Consulting
app.include_router(consultations_router, tags=["Consultations"])
app.include_router(consulting_router)

# Admin
app.include_router(token_admin_router)
app.include_router(admin_system_router)
app.include_router(consultation_schedule_router)

# Virus List
app.include_router(virus_list_router, tags=["Virus List"])

# ML
app.include_router(ml_training_router, tags=["ML Training"])
app.include_router(sensor_live_drift_router)
app.include_router(sensor_devices_router)

# Recovered V2/V6 classification
app.include_router(ml_multiclassify_router)

# V2 versus V6 comparison
app.include_router(compare_router, prefix="/classify")
#Government
app.include_router(government_router)

# Marketplace
app.include_router(payments.router, prefix="/payments", tags=["Payments"])
app.include_router(stripe_router, prefix="/store", tags=["Stripe"])
app.include_router(stripe_webhook_router, tags=["Stripe Webhook"])
app.include_router(store_router, tags=["Store"])
app.include_router(cart_router, tags=["Cart"])
app.include_router(checkout_router)
app.include_router(payment_webhook_router)
app.include_router(payments_router)

init_receipts(app)


# ---------------------------
# EMAIL SENDER
# ---------------------------

from pydantic import BaseModel
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

EMAIL_USER = os.getenv("EMAIL_USER")
EMAIL_PASS = os.getenv("EMAIL_PASS")


class EmailRequest(BaseModel):
    to: str
    subject: str
    message: str


@app.post("/send-email")
def send_email(req: EmailRequest):
    msg = MIMEMultipart("alternative")
    msg["Subject"] = req.subject
    msg["From"] = EMAIL_USER
    msg["To"] = req.to

    html = f"""
    <html>
      <body>
        <h2>{req.subject}</h2>
        <p>{req.message}</p>
      </body>
    </html>
    """

    msg.attach(MIMEText(req.message, "plain"))
    msg.attach(MIMEText(html, "html"))

    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(EMAIL_USER, EMAIL_PASS)
            server.sendmail(msg["From"], [msg["To"]], msg.as_string())

        return {"status": "sent", "to": req.to}

    except Exception as e:
        return {"status": "error", "details": str(e)}


# ---------------------------
# ROOT HEALTH CHECK (REQUIRED FOR RENDER)
# ---------------------------

@app.get("/")
def root():
    return {"status": "ok", "message": "AI Biosensing API is running"}


# ---------------------------
# UVICORN ENTRYPOINT
# ---------------------------

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
