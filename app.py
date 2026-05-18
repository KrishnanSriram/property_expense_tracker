import sqlite3
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, Form, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

DB_PATH = "rent_tracker.db"
templates = Jinja2Templates(directory="templates")


# ---------------------------------------------------------------------------
# Database helpers
# ---------------------------------------------------------------------------

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_db()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS properties (
            id             INTEGER PRIMARY KEY AUTOINCREMENT,
            name           TEXT    NOT NULL,
            address        TEXT    NOT NULL,
            purchase_price REAL,
            notes          TEXT,
            created_at     TEXT    DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS expenses (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            property_id INTEGER NOT NULL,
            month       TEXT    NOT NULL,
            category    TEXT    NOT NULL,
            amount      REAL    NOT NULL,
            description TEXT,
            FOREIGN KEY (property_id) REFERENCES properties(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS rent_payments (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            property_id INTEGER NOT NULL,
            month       TEXT    NOT NULL,
            amount      REAL    NOT NULL,
            tenant_name TEXT,
            notes       TEXT,
            FOREIGN KEY (property_id) REFERENCES properties(id) ON DELETE CASCADE
        );
    """)
    conn.commit()
    conn.close()


# ---------------------------------------------------------------------------
# App lifespan — runs init_db once on startup
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(lifespan=lifespan)
app.mount("/static", StaticFiles(directory="static"), name="static")


# ---------------------------------------------------------------------------
# Shared rendering helpers
# ---------------------------------------------------------------------------

def _render_detail(request: Request, prop_id: int) -> HTMLResponse:
    conn = get_db()
    prop = conn.execute("SELECT * FROM properties WHERE id = ?", (prop_id,)).fetchone()
    expenses = conn.execute(
        "SELECT * FROM expenses WHERE property_id = ? ORDER BY month DESC", (prop_id,)
    ).fetchall()
    rent_payments = conn.execute(
        "SELECT * FROM rent_payments WHERE property_id = ? ORDER BY month DESC", (prop_id,)
    ).fetchall()
    conn.close()

    total_expenses = sum(e["amount"] for e in expenses)
    total_rent = sum(r["amount"] for r in rent_payments)
    net = total_rent - total_expenses

    return templates.TemplateResponse(
        request,
        "partials/property_detail.html",
        {
            "prop": prop,
            "expenses": expenses,
            "rent_payments": rent_payments,
            "total_expenses": total_expenses,
            "total_rent": total_rent,
            "net": net,
        },
    )


def _render_property_list(request: Request) -> HTMLResponse:
    conn = get_db()
    properties = conn.execute("SELECT * FROM properties ORDER BY name").fetchall()
    conn.close()
    return templates.TemplateResponse(
        request, "partials/property_list.html", {"properties": properties}
    )


# ---------------------------------------------------------------------------
# Routes — Home
# ---------------------------------------------------------------------------

@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    conn = get_db()
    properties = conn.execute("SELECT * FROM properties ORDER BY name").fetchall()
    conn.close()
    return templates.TemplateResponse(
        request, "index.html", {"properties": properties}
    )


# ---------------------------------------------------------------------------
# Routes — Properties
# ---------------------------------------------------------------------------

@app.post("/properties/add", response_class=HTMLResponse)
async def add_property(
    request: Request,
    name: str = Form(...),
    address: str = Form(...),
    purchase_price: Optional[float] = Form(None),
    notes: str = Form(""),
):
    conn = get_db()
    conn.execute(
        "INSERT INTO properties (name, address, purchase_price, notes) VALUES (?, ?, ?, ?)",
        (name, address, purchase_price, notes),
    )
    conn.commit()
    conn.close()
    return _render_property_list(request)


@app.delete("/properties/{prop_id}/delete", response_class=HTMLResponse)
async def delete_property(request: Request, prop_id: int):
    conn = get_db()
    conn.execute("DELETE FROM properties WHERE id = ?", (prop_id,))
    conn.commit()
    conn.close()
    return _render_property_list(request)


@app.get("/properties/{prop_id}", response_class=HTMLResponse)
async def property_detail(request: Request, prop_id: int):
    return _render_detail(request, prop_id)


# ---------------------------------------------------------------------------
# Routes — Expenses
# ---------------------------------------------------------------------------

@app.post("/expenses/add", response_class=HTMLResponse)
async def add_expense(
    request: Request,
    property_id: int = Form(...),
    month: str = Form(...),
    category: str = Form(...),
    amount: float = Form(...),
    description: str = Form(""),
):
    conn = get_db()
    conn.execute(
        "INSERT INTO expenses (property_id, month, category, amount, description) VALUES (?, ?, ?, ?, ?)",
        (property_id, month, category, amount, description),
    )
    conn.commit()
    conn.close()
    return _render_detail(request, property_id)


@app.delete("/expenses/{expense_id}/delete", response_class=HTMLResponse)
async def delete_expense(request: Request, expense_id: int):
    conn = get_db()
    row = conn.execute(
        "SELECT property_id FROM expenses WHERE id = ?", (expense_id,)
    ).fetchone()
    prop_id = row["property_id"]
    conn.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
    conn.commit()
    conn.close()
    return _render_detail(request, prop_id)


# ---------------------------------------------------------------------------
# Routes — Rent Payments
# ---------------------------------------------------------------------------

@app.post("/rent/add", response_class=HTMLResponse)
async def add_rent(
    request: Request,
    property_id: int = Form(...),
    month: str = Form(...),
    amount: float = Form(...),
    tenant_name: str = Form(""),
    notes: str = Form(""),
):
    conn = get_db()
    conn.execute(
        "INSERT INTO rent_payments (property_id, month, amount, tenant_name, notes) VALUES (?, ?, ?, ?, ?)",
        (property_id, month, amount, tenant_name, notes),
    )
    conn.commit()
    conn.close()
    return _render_detail(request, property_id)


@app.delete("/rent/{rent_id}/delete", response_class=HTMLResponse)
async def delete_rent(request: Request, rent_id: int):
    conn = get_db()
    row = conn.execute(
        "SELECT property_id FROM rent_payments WHERE id = ?", (rent_id,)
    ).fetchone()
    prop_id = row["property_id"]
    conn.execute("DELETE FROM rent_payments WHERE id = ?", (rent_id,))
    conn.commit()
    conn.close()
    return _render_detail(request, prop_id)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=5000, reload=True)