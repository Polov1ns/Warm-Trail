from contextlib import asynccontextmanager
from datetime import datetime, timezone
import re
import time
import uuid
import json

from fastapi import FastAPI, Request, Depends, Form, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import database
from database import get_db, Base
from models import AIChatMessage, User, Pet, Product, ProductReview, ShelterRequest
from auth import hash_password, verify_password, create_session_token, get_current_user
from seed import seed_database
from app.chat_routes import router as chat_router
from app.migrations import migrate_review_table, migrate_shelter_request_table
from app.review_moderation import moderate_review_sync
from app.routes import router as prototype_router
from app.schemas import ErrorResponse
from app.service import PrototypeService
from app.settings import load_settings
from app.storage import PrototypeStorage
from app.telemetry import log_event, new_request_id
from app.ui_contract import build_ui_contract


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = load_settings()
    app.state.settings = settings
    app.state.started_at = time.monotonic()
    database.configure_database(settings.db_path)
    prototype_storage = PrototypeStorage(settings)
    prototype_storage.initialize()
    app.state.prototype_storage = prototype_storage
    app.state.prototype_service = PrototypeService(settings, prototype_storage)
    Base.metadata.create_all(bind=database.engine)
    migrate_review_table(database.engine)
    migrate_shelter_request_table(database.engine)
    db = database.SessionLocal()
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
app.include_router(chat_router)

app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")


@app.exception_handler(RequestValidationError)
async def request_validation_error(request: Request, exc: RequestValidationError):
    request_id = new_request_id()
    errors_by_field: dict[str, list[str]] = {}
    for error in exc.errors():
        location = error.get("loc", ())
        field = str(location[-1]) if location else "request"
        errors_by_field.setdefault(field, []).append("Перевірте введене значення.")
    if hasattr(request.app.state, "settings"):
        log_event(
            request.app.state.settings,
            request_id,
            "controller",
            "request_validation_failed",
            fields=list(errors_by_field),
        )
    body = ErrorResponse(
        error={
            "kind": "validation",
            "message": "Перевірте поля форми та спробуйте ще раз.",
            "retryable": False,
            "request_id": request_id,
            "fields": errors_by_field,
        }
    )
    return JSONResponse(status_code=422, content=body.model_dump(exclude_none=True))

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
    published_reviews = db.query(ProductReview).filter(ProductReview.moderation_status == "published").all()
    reviews = sorted(published_reviews, key=lambda item: (item.created_at, item.id), reverse=True)[:9]
    review_count = len(published_reviews)
    review_average = round(sum(item.rating for item in published_reviews) / review_count, 1) if review_count else 0
    review_distribution = {
        rating: sum(1 for item in published_reviews if item.rating == rating)
        for rating in range(5, 0, -1)
    }
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "shelter_name": "Теплий Слід",
            "pets": pets,
            "products": products,
            "reviews": reviews,
            "review_count": review_count,
            "review_average": review_average,
            "review_distribution": review_distribution,
            "current_user": current_user,
            "ui_limits": build_ui_contract(),
            "review_idempotency_key": str(uuid.uuid4()),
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
            "ui_limits": build_ui_contract(),
        },
    )


@app.post("/auth/register")
def register(
    request: Request,
    name: str = Form(...),
    email: str = Form(...),
    phone: str = Form(""),
    password: str = Form(...),
    db: Session = Depends(get_db),
):
    clean_name = name.strip()
    clean_email = email.strip().lower()
    clean_phone = phone.strip()
    if (
        not clean_name
        or len(clean_name) > 120
        or len(clean_email) > 180
        or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", clean_email)
        or len(clean_phone) > 40
        or not 6 <= len(password) <= 128
    ):
        return RedirectResponse(url="/?auth_error=invalid_registration", status_code=303)
    existing = db.query(User).filter(User.email == clean_email).first()
    if existing:
        return RedirectResponse(url="/?auth_error=email_exists", status_code=303)

    user = User(
        name=clean_name,
        email=clean_email,
        phone=clean_phone or None,
        password_hash=hash_password(password),
        role="user",
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return RedirectResponse(url="/?auth_error=email_exists", status_code=303)
    db.refresh(user)

    token = create_session_token(user.id)
    response = RedirectResponse(url="/dashboard", status_code=303)
    response.set_cookie(
        key="session_token",
        value=token,
        httponly=True,
        samesite="lax",
        secure=request.url.scheme == "https",
    )
    return response


@app.post("/auth/login")
def login(
    request: Request,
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
    response.set_cookie(
        key="session_token",
        value=token,
        httponly=True,
        samesite="lax",
        secure=request.url.scheme == "https",
    )
    return response


def _review_redirect_msg(moderation_status: str) -> str:
    if moderation_status == "removed":
        return "review_rejected"
    if moderation_status in {"manual_review", "pending"}:
        return "review_pending_manual"
    return "review_added"


@app.post("/reviews")
def create_product_review(
    request: Request,
    rating: int = Form(...),
    text: str = Form(""),
    idempotency_key: str | None = Form(None),
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_current_user),
):
    if not current_user:
        return RedirectResponse(url="/?auth_error=login_required#reviews", status_code=303)
    review_text = text.strip()
    if idempotency_key:
        try:
            normalized_key = str(uuid.UUID(idempotency_key))
        except ValueError:
            return RedirectResponse(url="/?msg=review_invalid#reviews", status_code=303)
    else:
        normalized_key = str(uuid.uuid4())
    if not 1 <= rating <= 5 or len(review_text) > 2000:
        return RedirectResponse(url="/?msg=review_invalid#reviews", status_code=303)
    existing_review = (
        db.query(ProductReview)
        .filter_by(user_id=current_user.id, idempotency_key=normalized_key)
        .first()
    )
    if existing_review:
        return RedirectResponse(url=f"/?msg={_review_redirect_msg(existing_review.moderation_status)}#reviews", status_code=303)
    review = ProductReview(
        user_id=current_user.id,
        product_id=None,
        idempotency_key=normalized_key,
        rating=rating,
        text=review_text or None,
        moderation_status="pending",
    )
    db.add(review)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing_review = (
            db.query(ProductReview)
            .filter_by(user_id=current_user.id, idempotency_key=normalized_key)
            .first()
        )
        if existing_review:
            return RedirectResponse(url=f"/?msg={_review_redirect_msg(existing_review.moderation_status)}#reviews", status_code=303)
        raise
    settings = request.app.state.settings
    prototype_storage: PrototypeStorage = request.app.state.prototype_storage
    moderated = moderate_review_sync(

        review.id,
        settings,
        prototype_storage,
        db,
    )
    msg_key = _review_redirect_msg(moderated.moderation_status if moderated else "manual_review")
    return RedirectResponse(url=f"/?msg={msg_key}#reviews", status_code=303)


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
    flagged_reviews = []
    removable_reviews = []
    pending_reviews = []
    adoption_assessments = []
    if current_user.role == "admin":
        all_requests = db.query(ShelterRequest).order_by(ShelterRequest.created_at.desc()).all()
        all_pets = db.query(Pet).order_by(Pet.id.desc()).all()
        all_products = db.query(Product).order_by(Product.id.desc()).all()
        removable_reviews = db.query(ProductReview).filter(ProductReview.moderation_status == "published").order_by(ProductReview.created_at.desc()).limit(30).all()
        pending_reviews = db.query(ProductReview).filter(ProductReview.moderation_status == "pending").order_by(ProductReview.created_at.desc()).limit(30).all()
        adoption_assessments = db.query(AIChatMessage).filter(AIChatMessage.role == "notice", AIChatMessage.metadata_json.like('%adoption_assessment%')).order_by(AIChatMessage.created_at.desc()).limit(30).all()
        flagged_reviews = (
            db.query(ProductReview)
            .filter(ProductReview.moderation_status == "removed")
            .order_by(ProductReview.created_at.desc())
            .all()
        )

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
            "flagged_reviews": flagged_reviews,
            "removable_reviews": removable_reviews,
            "pending_reviews": pending_reviews,
            "adoption_assessments": adoption_assessments,
            "ui_limits": build_ui_contract(),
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
    pet_id: int | None = Form(None),
    pet_name: str = Form(""),
    species: str = Form(""),
    breed: str = Form(""),
    age: str = Form(""),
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

    if pet_id is not None:
        selected_pet = db.query(Pet).filter(Pet.id == pet_id).first()
        if selected_pet is None:
            raise HTTPException(status_code=404, detail="Тварину не знайдено")
        pet_name = selected_pet.name
        species = selected_pet.species
        breed = selected_pet.breed or "Метис"
        age = selected_pet.age
        gender = selected_pet.gender
        photo = selected_pet.photo

    req = ShelterRequest(
        user_id=current_user.id,
        pet_id=pet_id,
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


@app.post("/admin/reviews/{review_id}/retry")
def admin_retry_review_moderation(
    review_id: int,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    review = db.query(ProductReview).filter(ProductReview.id == review_id).first()
    if review is None:
        raise HTTPException(status_code=404, detail="Відгук не знайдено")
    review.moderation_status = "pending"
    review.moderation_reason = "Очікує повторної AI-перевірки."
    db.commit()
    moderate_review_sync(review_id, request.app.state.settings, request.app.state.prototype_storage, db)
    return RedirectResponse(url="/dashboard?msg=review_pending_manual", status_code=303)


@app.post("/admin/reviews/{review_id}/approve")
def admin_approve_review(
    review_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    review = db.query(ProductReview).filter(ProductReview.id == review_id).first()
    if review is None:
        raise HTTPException(status_code=404, detail="Відгук не знайдено")
    previous_reason = review.moderation_reason
    review.moderation_status = "published"
    review.moderated_at = datetime.now(timezone.utc)
    review.moderation_reason = (
        f"Менеджер підтвердив публікацію. Причина автоматичного сигналу: {previous_reason}"
        if previous_reason
        else "Менеджер підтвердив публікацію."
    )
    db.commit()
    return RedirectResponse(url="/dashboard?msg=review_approved", status_code=303)


@app.post("/admin/reviews/{review_id}/remove")
def admin_remove_review(
    review_id: int,
    reason: str = Form("Видалено адміністратором після ручного перегляду."),
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    review = db.query(ProductReview).filter(ProductReview.id == review_id).first()
    if review is None:
        raise HTTPException(status_code=404, detail="Відгук не знайдено")
    review.moderation_status = "removed"
    review.moderated_at = datetime.now(timezone.utc)
    clean_reason = reason.strip() or "Видалено адміністратором після ручного перегляду."
    review.moderation_reason = clean_reason
    db.add(AIChatMessage(
        user_id=review.user_id,
        role="notice",
        content=f"Адміністратор видалив ваш відгук. Причина: {clean_reason}",
        metadata_json=json.dumps({
            "kind": "review_removed_by_admin",
            "review_id": review.id,
            "reason": clean_reason,
        }, ensure_ascii=False),
    ))
    db.commit()
    return RedirectResponse(url="/dashboard?msg=review_removed", status_code=303)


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
        db.query(ProductReview).filter(ProductReview.product_id == product_id).delete(
            synchronize_session=False
        )
        db.delete(product)
        db.commit()
    return RedirectResponse(url="/dashboard?msg=product_deleted", status_code=303)