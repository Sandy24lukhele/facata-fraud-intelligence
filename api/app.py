
"""
Facata fraud scoring API.

Uses engine_facata.json for transaction scoring.
Evaluated on synthetic and public synthetic data only.
"""

import importlib.util
import json
import os
import threading
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from engine.scoring import FraudEngine


ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "engine_facata.json"

app = FastAPI(
    title="Facata Fraud Detection API",
    description=(
        "Prototype API for transaction risk scoring and "
        "SMS scam analysis. Evaluated on synthetic data."
    ),
    version="1.0.0",
)

# Allow local development and the deployed Vercel frontend.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3003",
        "http://127.0.0.1:3003",
        "https://facata-fraud-intelligence.vercel.app",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Load Facata-specific scoring configuration.
try:
    with CONFIG_PATH.open("r", encoding="utf-8") as config_file:
        engine_config = json.load(config_file)

    engine = FraudEngine(engine_config)

except (OSError, json.JSONDecodeError, TypeError, ValueError) as err:
    raise RuntimeError(
        f"Could not load Facata configuration from {CONFIG_PATH}: {err}"
    ) from err


# The engine maintains in-memory history.
lock = threading.Lock()


# Load SMS scam analyser.
_spec = importlib.util.spec_from_file_location(
    "analyzer",
    ROOT / "scam-analyzer" / "analyzer.py",
)

if _spec is None or _spec.loader is None:
    raise RuntimeError("Could not load the scam message analyser.")

analyzer = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(analyzer)


def check_key(x_api_key: Optional[str] = Header(default=None)):
    expected = os.environ.get("FRAUD_SHIELD_API_KEY")

    if expected and x_api_key != expected:
        raise HTTPException(
            status_code=401,
            detail="Invalid or missing API key",
        )


class Transaction(BaseModel):
    txn_id: str
    timestamp: datetime
    account_id: str
    receiver_id: str
    amount: float = Field(gt=0)
    device_id: Optional[str] = None
    sim_changed_48h: bool = False


class Message(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


@app.get("/health")
def health():
    return {
        "status": "ok",
        "project": "Facata",
        "transaction_engine": "ready",
        "message_analyser": "ready",
        "configuration": CONFIG_PATH.name,
    }


@app.post("/score", dependencies=[Depends(check_key)])
def score(txn: Transaction):
    try:
        with lock:
            return engine.score(txn.model_dump())

    except ValueError as err:
        raise HTTPException(
            status_code=409,
            detail=str(err),
        )


@app.post("/score-message", dependencies=[Depends(check_key)])
def score_message(body: Message):
    points, level, reasons = analyzer.analyze(body.message)

    return {
        "score": points,
        "level": level,
        "reasons": [
            {
                "rule": name,
                "points": points_awarded,
                "why": explanation,
            }
            for name, points_awarded, explanation in reasons
        ],
    }
