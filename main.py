from contextlib import asynccontextmanager
import time

from fastapi import FastAPI, Request, Depends, Form, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from database import engine, SessionLocal, get_db, Base
from models import User, Pet, Product, ShelterRequest
from auth import hash_password, verify_password, create_session_token, get_current_user
from seed import seed_database
from app.routes import router as prototype_router
from app.service import PrototypeService
from app.settings import load_settings
from app.storage import PrototypeStorage


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = load_settings()
    app.state.settings = settings
    app.state.started_at = time.monotonic()
    prototype_storage = PrototypeStorage(settings)
    prototype_storage.initialize()
    app.state.prototype_storage = prototype_storage
    app.state.prototype_service = PrototypeService(settings, prototype_storage)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()
    try:
        yield
    finally:
        prototype_storage.close()


app = FastAPI(title="Притулок «Теплий Слід»", lifespan=lifespan)
app.include_router(prototype_router)

app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

DEFAULT_PET_PHOTO = "https://images.unsplash.com/photo-1548199973-03cce0bbc87b?auto=format&fit=crop&w=800&q=80"
DEFAULT_PRODUCT_PHOTO = "https://images.unsplash.com/photo-1589924691995-400dc9ecc119?auto=format&fit=crop&w=800&q=80"


@app.get("/", response_class=HTMLResponse)
def home(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_current_user),
):
    pets = db.query(Pet).order_by(Pet.id.desc()).all()
    products = db.query(Product).order_by(Product.id.desc()).all()
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "shelter_name": "Теплий Слід",
            "pets": pets,
            "products": products,
            "current_user": current_user,
        },
    )


@app.get("/animals", response_class=HTMLResponse)
def animals_catalog(
    request: Request,
    status: str = "Усі",
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_current_user),
):
    query = db.query(Pet).order_by(Pet.id.desc())
    if status in {"Шукає дім", "Знайшов дім", "Під питанням"}:
        query = query.filter(Pet.status == status)
    pets = query.all()
    return templates.TemplateResponse(
        request=request,
        name="animals.html",
        context={
            "shelter_name": "Теплий Слід",
            "pets": pets,
            "selected_status": status,
            "current_user": current_user,
        },
    )


@app.post("/auth/register")
def register(
    name: str = Form(...),
    email: str = Form(...),
    phone: str = Form(""),
    password: str = Form(...),
    db: Session = Depends(get_db),
):
    clean_email = email.strip().lower()
    existing = db.query(User).filter(User.email == clean_email).first()
    if existing:
        return RedirectResponse(url="/?auth_error=email_exists", status_code=303)

    user = User(
        name=name.strip(),
        email=clean_email,
        phone=phone.strip() or None,
        password_hash=hash_password(password),
        role="user",
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_session_token(user.id)
    response = RedirectResponse(url="/dashboard", status_code=303)
    response.set_cookie(key="session_token", value=token, httponly=True, samesite="lax")
    return response


@app.post("/auth/login")
def login(
    email: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db),
):
    clean_email = email.strip().lower()
    user = db.query(User).filter(User.email == clean_email).first()
    if not user or not verify_password(password, user.password_hash):
        return RedirectResponse(url="/?auth_error=invalid_credentials", status_code=303)

    token = create_session_token(user.id)
    response = RedirectResponse(url="/dashboard", status_code=303)
    response.set_cookie(key="session_token", value=token, httponly=True, samesite="lax")
    return response


@app.post("/auth/logout")
def logout():
    response = RedirectResponse(url="/", status_code=303)
    response.delete_cookie("session_token")
    return response


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_current_user),
):
    if not current_user:
        return RedirectResponse(url="/?auth_error=login_required", status_code=303)

    my_requests = (
        db.query(ShelterRequest)
        .filter(ShelterRequest.user_id == current_user.id)
        .order_by(ShelterRequest.created_at.desc())
        .all()
    )

    all_requests = []
    all_pets = []
    all_products = []
    if current_user.role == "admin":
        all_requests = db.query(ShelterRequest).order_by(ShelterRequest.created_at.desc()).all()
        all_pets = db.query(Pet).order_by(Pet.id.desc()).all()
        all_products = db.query(Product).order_by(Product.id.desc()).all()

    return templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context={
            "shelter_name": "Теплий Слід",
            "current_user": current_user,
            "my_requests": my_requests,
            "all_requests": all_requests,
            "all_pets": all_pets,
            "all_products": all_products,
        },
    )


@app.post("/dashboard/profile")
def update_profile(
    name: str = Form(...),
    phone: str = Form(""),
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_current_user),
):
    if not current_user:
        return RedirectResponse(url="/?auth_error=login_required", status_code=303)

    current_user.name = name.strip()
    current_user.phone = phone.strip() or None
    db.commit()
    return RedirectResponse(url="/dashboard?msg=profile_updated", status_code=303)


@app.post("/dashboard/requests")
def create_shelter_request(
    pet_name: str = Form(""),
    species: str = Form(...),
    breed: str = Form(""),
    age: str = Form(...),
    gender: str = Form("Не вказано"),
    health_status: str = Form(...),
    photo: str = Form(""),
    reason: str = Form(...),
    agreement: str = Form(...),
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_current_user),
):
    if not current_user:
        return RedirectResponse(url="/?auth_error=login_required", status_code=303)

    req = ShelterRequest(
        user_id=current_user.id,
        pet_name=pet_name.strip() or "Без клички",
        species=species.strip(),
        breed=breed.strip() or "Метис / Не вказано",
        age=age.strip(),
        gender=gender.strip(),
        health_status=health_status.strip(),
        photo=photo.strip() or DEFAULT_PET_PHOTO,
        reason=reason.strip(),
        status="На розгляді",
    )
    db.add(req)
    db.commit()
    return RedirectResponse(url="/dashboard?msg=request_sent", status_code=303)


def require_admin(current_user: User | None = Depends(get_current_user)) -> User:
    if not current_user or current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Доступ заборонено")
    return current_user


@app.post("/admin/requests/{req_id}/approve")
def approve_request(
    req_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    req = db.query(ShelterRequest).filter(ShelterRequest.id == req_id).first()
    if req and req.status == "На розгляді":
        req.status = "Схвалена"
        new_pet = Pet(
            name=req.pet_name or "Новий підопічний",
            species=req.species,
            breed=req.breed or "Метис",
            age=req.age,
            gender=req.gender or "Не вказано",
            short_description=f"{req.species}, {req.age}. Стан здоров'я: {req.health_status[:120]}.",
            detailed_description=f"Стан здоров'я: {req.health_status}. Історія потрапляння до притулку: {req.reason}",
            photo=req.photo or DEFAULT_PET_PHOTO,
            status="Шукає дім",
            tags=f"{req.species.lower()}, з заявки",
        )
        db.add(new_pet)
        db.commit()
    return RedirectResponse(url="/dashboard?msg=request_approved", status_code=303)


@app.post("/admin/requests/{req_id}/reject")
def reject_request(
    req_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    req = db.query(ShelterRequest).filter(ShelterRequest.id == req_id).first()
    if req and req.status == "На розгляді":
        req.status = "Відхилена"
        db.commit()
    return RedirectResponse(url="/dashboard?msg=request_rejected", status_code=303)


@app.post("/admin/pets/add")
def admin_add_pet(
    name: str = Form(...),
    species: str = Form(...),
    breed: str = Form(""),
    age: str = Form(...),
    gender: str = Form(...),
    short_description: str = Form(...),
    detailed_description: str = Form(...),
    photo: str = Form(""),
    status: str = Form("Шукає дім"),
    tags: str = Form(""),
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    pet = Pet(
        name=name.strip(),
        species=species.strip(),
        breed=breed.strip() or "Метис",
        age=age.strip(),
        gender=gender.strip(),
        short_description=short_description.strip(),
        detailed_description=detailed_description.strip(),
        photo=photo.strip() or DEFAULT_PET_PHOTO,
        status=status,
        tags=tags.strip(),
    )
    db.add(pet)
    db.commit()
    return RedirectResponse(url="/dashboard?msg=pet_added", status_code=303)


@app.post("/admin/pets/{pet_id}/status")
def admin_update_pet_status(
    pet_id: int,
    status: str = Form(...),
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    pet = db.query(Pet).filter(Pet.id == pet_id).first()
    if pet and status in {"Шукає дім", "Знайшов дім", "Під питанням"}:
        pet.status = status
        db.commit()
    return RedirectResponse(url="/dashboard?msg=pet_updated", status_code=303)


@app.post("/admin/pets/{pet_id}/delete")
def admin_delete_pet(
    pet_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    pet = db.query(Pet).filter(Pet.id == pet_id).first()
    if pet:
        db.delete(pet)
        db.commit()
    return RedirectResponse(url="/dashboard?msg=pet_deleted", status_code=303)


@app.post("/admin/products/add")
def admin_add_product(
    title: str = Form(...),
    category: str = Form(...),
    description: str = Form(...),
    price: float = Form(...),
    photo: str = Form(""),
    in_stock: str = Form("true"),
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    product = Product(
        title=title.strip(),
        category=category.strip(),
        description=description.strip(),
        price=price,
        photo=photo.strip() or DEFAULT_PRODUCT_PHOTO,
        in_stock=(in_stock == "true"),
    )
    db.add(product)
    db.commit()
    return RedirectResponse(url="/dashboard?msg=product_added", status_code=303)


@app.post("/admin/products/{product_id}/delete")
def admin_delete_product(
    product_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    product = db.query(Product).filter(Product.id == product_id).first()
    if product:
        db.delete(product)
        db.commit()
    return RedirectResponse(url="/dashboard?msg=product_deleted", status_code=303)