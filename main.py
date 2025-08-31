from fastapi import FastAPI, Depends, Request, Form, HTTPException, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from datetime import date
from .database import Base, engine, SessionLocal
from . import models
from .auth import hash_password, verify_password, set_session_cookie, get_current_user_id
import os

app = FastAPI(title="Poultry Farm App")
app.mount("/static", StaticFiles(directory=os.path.join(os.path.dirname(__file__), "static")), name="static")
templates = Jinja2Templates(directory=os.path.join(os.path.dirname(__file__), "templates"))

# DB setup
Base.metadata.create_all(bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def get_current_user(db: Session, request: Request):
    uid = get_current_user_id(request)
    if not uid:
        return None
    return db.query(models.User).filter(models.User.id == uid).first()

@app.get("/", response_class=HTMLResponse)
def home(request: Request, db: Session = Depends(get_db)):
    user = get_current_user(db, request)
    if user:
        return RedirectResponse(url="/dashboard", status_code=302)
    return templates.TemplateResponse("login.html", {"request": request, "error": None})

@app.post("/login")
def login(request: Request, username: str = Form(...), password: str = Form(...), db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.username == username).first()
    if not user or not verify_password(password, user.password_hash):
        return templates.TemplateResponse("login.html", {"request": request, "error": "Invalid credentials"})
    resp = RedirectResponse(url="/dashboard", status_code=302)
    set_session_cookie(resp, user.id)
    return resp

@app.get("/logout")
def logout():
    resp = RedirectResponse(url="/", status_code=302)
    resp.delete_cookie("session")
    return resp

@app.get("/seed")
def seed(db: Session = Depends(get_db)):
    # Create default users and demo data if not exists
    if not db.query(models.User).first():
        m = models.User(username="manager", full_name="Manager", role=models.Role.manager, password_hash=hash_password("manager123"))
        a = models.User(username="accountant", full_name="Accountant", role=models.Role.accountant, password_hash=hash_password("accountant123"))
        l = models.User(username="ls", full_name="Line Supervisor", role=models.Role.ls, password_hash=hash_password("ls123"))
        db.add_all([m,a,l])
        w = models.Warehouse(name="Main Warehouse", location="Hazaribagh", feed_stock_kg=1000)
        f1 = models.Farm(name="Farm A", address="Village A", current_feed_kg=200)
        f2 = models.Farm(name="Farm B", address="Village B", current_feed_kg=150)
        db.add_all([w, f1, f2])
        db.commit()
        db.refresh(f1); db.refresh(f2); db.refresh(l)
        alloc1 = models.Allocation(farm_id=f1.id, ls_id=l.id)
        db.add(alloc1)
        db.commit()
    return {"status": "ok"}

@app.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request, db: Session = Depends(get_db)):
    user = get_current_user(db, request)
    if not user:
        return RedirectResponse(url="/", status_code=302)
    if user.role == models.Role.manager:
        farms = db.query(models.Farm).all()
        warehouses = db.query(models.Warehouse).all()
        allocs = db.query(models.Allocation).all()
        return templates.TemplateResponse("dashboard_manager.html", {"request": request, "user": user, "farms": farms, "warehouses": warehouses, "allocs": allocs})
    elif user.role == models.Role.accountant:
        farms = db.query(models.Farm).all()
        warehouses = db.query(models.Warehouse).all()
        return templates.TemplateResponse("dashboard_accountant.html", {"request": request, "user": user, "farms": farms, "warehouses": warehouses})
    else:
        # LS
        alloc_farm_ids = [a.farm_id for a in db.query(models.Allocation).filter(models.Allocation.ls_id == user.id).all()]
        farms = db.query(models.Farm).filter(models.Farm.id.in_(alloc_farm_ids)).all() if alloc_farm_ids else []
        return templates.TemplateResponse("dashboard_ls.html", {"request": request, "user": user, "farms": farms})

# Create farm (manager/accountant)
@app.post("/farms/create")
def create_farm(request: Request, name: str = Form(...), address: str = Form(""), db: Session = Depends(get_db)):
    user = get_current_user(db, request)
    if not user or user.role not in [models.Role.manager, models.Role.accountant]:
        raise HTTPException(status_code=403, detail="Not allowed")
    farm = models.Farm(name=name, address=address, current_feed_kg=0.0)
    db.add(farm); db.commit()
    return RedirectResponse(url="/dashboard", status_code=302)

# Create warehouse (accountant only)
@app.post("/warehouses/create")
def create_warehouse(request: Request, name: str = Form(...), location: str = Form(""), stock: float = Form(0.0), db: Session = Depends(get_db)):
    user = get_current_user(db, request)
    if not user or user.role != models.Role.accountant:
        raise HTTPException(status_code=403, detail="Not allowed")
    w = models.Warehouse(name=name, location=location, feed_stock_kg=stock)
    db.add(w); db.commit()
    return RedirectResponse(url="/dashboard", status_code=302)

# Allocate farm to LS (manager)
@app.post("/allocations/create")
def create_allocation(request: Request, farm_id: int = Form(...), ls_username: str = Form(...), db: Session = Depends(get_db)):
    user = get_current_user(db, request)
    if not user or user.role != models.Role.manager:
        raise HTTPException(status_code=403, detail="Not allowed")
    ls = db.query(models.User).filter(models.User.username == ls_username, models.User.role == models.Role.ls).first()
    if not ls:
        raise HTTPException(status_code=400, detail="LS not found")
    alloc = models.Allocation(farm_id=farm_id, ls_id=ls.id)
    db.add(alloc); db.commit()
    return RedirectResponse(url="/dashboard", status_code=302)

# Move stock: warehouse -> farm (manager or LS)
@app.post("/stock/move")
def move_stock(request: Request, date_str: str = Form(...), warehouse_id: int = Form(...), farm_id: int = Form(...), qty_kg: float = Form(...), db: Session = Depends(get_db)):
    user = get_current_user(db, request)
    if not user or user.role not in [models.Role.manager, models.Role.ls]:
        raise HTTPException(status_code=403, detail="Not allowed")
    d = date.fromisoformat(date_str)
    w = db.query(models.Warehouse).get(warehouse_id)
    f = db.query(models.Farm).get(farm_id)
    if not w or not f: raise HTTPException(400, "Invalid IDs")
    if w.feed_stock_kg < qty_kg: raise HTTPException(400, "Not enough stock in warehouse")
    w.feed_stock_kg -= qty_kg
    f.current_feed_kg += qty_kg
    mov = models.StockMovement(date=d, from_warehouse_id=warehouse_id, to_farm_id=farm_id, quantity_kg=qty_kg, note="Dispatch")
    db.add(mov); db.commit()
    return RedirectResponse(url="/dashboard", status_code=302)

# Return stock: farm -> warehouse (manager or LS)
@app.post("/stock/return")
def return_stock(request: Request, date_str: str = Form(...), warehouse_id: int = Form(...), farm_id: int = Form(...), qty_kg: float = Form(...), db: Session = Depends(get_db)):
    user = get_current_user(db, request)
    if not user or user.role not in [models.Role.manager, models.Role.ls]:
        raise HTTPException(status_code=403, detail="Not allowed")
    d = date.fromisoformat(date_str)
    w = db.query(models.Warehouse).get(warehouse_id)
    f = db.query(models.Farm).get(farm_id)
    if not w or not f: raise HTTPException(400, "Invalid IDs")
    if f.current_feed_kg < qty_kg: raise HTTPException(400, "Not enough stock in farm")
    f.current_feed_kg -= qty_kg
    w.feed_stock_kg += qty_kg
    mov = models.StockMovement(date=d, from_warehouse_id=None, to_farm_id=None, quantity_kg=qty_kg, note=f"Return from Farm {f.id} to Warehouse {w.id}")
    db.add(mov); db.commit()
    return RedirectResponse(url="/dashboard", status_code=302)

# Record daily consumption (LS)
@app.post("/consumption/create")
def create_consumption(request: Request, date_str: str = Form(...), farm_id: int = Form(...), consumed_kg: float = Form(...), note: str = Form(""), db: Session = Depends(get_db)):
    user = get_current_user(db, request)
    if not user or user.role not in [models.Role.manager, models.Role.ls]:
        raise HTTPException(status_code=403, detail="Not allowed")
    d = date.fromisoformat(date_str)
    f = db.query(models.Farm).get(farm_id)
    if not f: raise HTTPException(400, "Invalid farm")
    if f.current_feed_kg < consumed_kg: raise HTTPException(400, "Not enough feed in farm")
    f.current_feed_kg -= consumed_kg
    c = models.FeedConsumption(date=d, farm_id=farm_id, consumed_kg=consumed_kg, note=note)
    db.add(c); db.commit()
    return RedirectResponse(url="/dashboard", status_code=302)

# Bird record (LS)
@app.post("/birds/create")
def create_birds(request: Request, date_str: str = Form(...), farm_id: int = Form(...), birds_count: int = Form(...), avg_weight_kg: float = Form(0.0), mortality: int = Form(0), note: str = Form(""), db: Session = Depends(get_db)):
    user = get_current_user(db, request)
    if not user or user.role not in [models.Role.manager, models.Role.ls]:
        raise HTTPException(status_code=403, detail="Not allowed")
    d = date.fromisoformat(date_str)
    rec = models.BirdRecord(date=d, farm_id=farm_id, birds_count=birds_count, avg_weight_kg=avg_weight_kg, mortality=mortality, note=note)
    db.add(rec); db.commit()
    return RedirectResponse(url="/dashboard", status_code=302)

@app.get("/reports/fcr/{farm_id}", response_class=HTMLResponse)
def fcr_report(farm_id: int, request: Request, db: Session = Depends(get_db)):
    # FCR = total feed consumed / (current birds * avg weight) — simplified
    farm = db.query(models.Farm).get(farm_id)
    if not farm:
        raise HTTPException(404, "Farm not found")
    consumptions = db.query(models.FeedConsumption).filter(models.FeedConsumption.farm_id == farm_id).all()
    birds = db.query(models.BirdRecord).filter(models.BirdRecord.farm_id == farm_id).all()
    total_consumed = sum(c.consumed_kg for c in consumptions)
    latest_birds = birds[-1] if birds else None
    denominator = None
    if latest_birds and latest_birds.avg_weight_kg and latest_birds.birds_count:
        denominator = latest_birds.birds_count * latest_birds.avg_weight_kg
    fcr = round(total_consumed / denominator, 3) if denominator and denominator > 0 else None
    return templates.TemplateResponse("report_fcr.html", {"request": request, "farm": farm, "total_consumed": total_consumed, "latest_birds": latest_birds, "fcr": fcr})

# Simple API (JSON) endpoints could be added similarly.

