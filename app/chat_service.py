import json
from pathlib import Path

from pydantic import ValidationError
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.context import estimate_tokens
from app.gateway import ProviderGateway
from app.privacy import redact_for_external_ai
from app.providers.base import ProviderError
from app.schemas import (
    ChatAssistantResult,
    ChatHistoryResponse,
    ChatInput,
    ChatMessageResponse,
    ChatPetRecommendation,
    ChatProductRecommendation,
    ChatResponse,
    ProviderMessage,
    ProviderRequest,
    ProviderResponse,
    PrototypeInput,
)
from app.settings import Settings
from app.telemetry import log_event, new_request_id
from models import AIChatMessage, AIChatTurn, Pet, Product, ProductReview


_PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / "chat" / "assistant-v1.md"
_FAQ_PATH = Path(__file__).resolve().parent / "data" / "shelter_faq.json"
_CHAT_SCHEMA_NAME = "shelter_chat_reply"
_SITE_SECTIONS = [
    {"path": "/", "name": "Головна сторінка", "purpose": "Огляд притулку, анкета сумісності, товари, відгуки"},
    {"path": "/animals", "name": "Усі тварини", "purpose": "Повний каталог підопічних із фільтром за статусом"},
    {"path": "/#shop-section", "name": "Товари та корм", "purpose": "Зоотовари притулку з кошиком та цінами"},
    {"path": "/#reviews", "name": "Відгуки спільноти", "purpose": "Перегляд та додавання загальних відгуків про притулок і сервіс"},
    {"path": "/dashboard", "name": "Особистий кабінет", "purpose": "Профіль, подача та статус заявок на передачу тварин"},
]


class AccountChatService:
    def __init__(self, settings: Settings, storage):
        self.settings = settings
        self.gateway = ProviderGateway(settings)
        self.gateway.bind_storage(storage)

    @staticmethod
    def history(db: Session, user_id: int) -> ChatHistoryResponse:
        rows = (
            db.query(AIChatMessage)
            .filter(AIChatMessage.user_id == user_id)
            .order_by(AIChatMessage.id.desc())
            .limit(100)
            .all()
        )
        return ChatHistoryResponse(
            messages=[
                ChatMessageResponse(
                    id=row.id,
                    role=row.role,
                    content=row.content,
                    created_at=row.created_at,
                    metadata=json.loads(row.metadata_json) if row.metadata_json else {},
                )
                for row in reversed(rows)
            ],
            message_max_length=1500,
        )

    def send(
        self,
        db: Session,
        user_id: int,
        payload: ChatInput,
        request_id: str | None = None,
    ) -> ChatResponse:
        message = payload.message.strip()
        if not message:
            raise ProviderError("invalid_input", "Напишіть повідомлення перед надсиланням.", status_code=422)
        request_id = request_id or new_request_id()
        turn = (
            db.query(AIChatTurn)
            .filter_by(user_id=user_id, idempotency_key=payload.idempotency_key)
            .first()
        )
        if turn and turn.status == "completed" and turn.response_json:
            return ChatResponse.model_validate_json(turn.response_json)
        if turn and turn.status == "pending":
            raise ProviderError(
                "request_in_progress",
                "Це повідомлення вже обробляється. Зачекайте на відповідь.",
                retryable=True,
                status_code=409,
            )
        if turn is None:
            turn = AIChatTurn(
                user_id=user_id,
                idempotency_key=payload.idempotency_key,
                request_id=request_id,
                user_text=message,
                status="pending",
            )
            db.add(turn)
        else:
            turn.request_id = request_id
            turn.user_text = message
            turn.status = "pending"
            turn.response_json = None
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            existing = (
                db.query(AIChatTurn)
                .filter_by(user_id=user_id, idempotency_key=payload.idempotency_key)
                .first()
            )
            if existing and existing.status == "completed" and existing.response_json:
                return ChatResponse.model_validate_json(existing.response_json)
            raise ProviderError(
                "request_in_progress",
                "Це повідомлення вже обробляється. Зачекайте на відповідь.",
                retryable=True,
                status_code=409,
            )

        log_event(
            self.settings,
            request_id,
            "service",
            "chat_turn_started",
            user_id=user_id,
            message_length=len(message),
        )
        try:
            output, available_pets, available_products, provider_response = self._generate(
                db,
                user_id,
                message,
                payload.mode,
                payload.selected_pet_id,
                request_id,
            )
            invalid_pet_ids = set(output.recommended_pet_ids) - set(available_pets)
            invalid_product_ids = set(output.recommended_product_ids) - set(available_products)
            if payload.selected_pet_id is not None and payload.selected_pet_id not in available_pets:
                raise ProviderError("invalid_input", "Обрану тварину не знайдено серед доступних у притулку.", status_code=422)
            if (
                invalid_pet_ids
                or invalid_product_ids
                or len(set(output.recommended_pet_ids)) != len(output.recommended_pet_ids)
                or len(set(output.recommended_product_ids)) != len(output.recommended_product_ids)
            ):
                raise ProviderError(
                    "invalid_output",
                    "Асистент повернув рекомендацію, яку не вдалося перевірити. Спробуйте ще раз.",
                    status_code=502,
                )

            user_message = AIChatMessage(
                user_id=user_id,
                role="user",
                content=message,
                request_id=request_id,
                idempotency_key=payload.idempotency_key,
            )
            db.add(user_message)
            db.flush()
            recommendations = [
                available_pets[pet_id]
                for pet_id in output.recommended_pet_ids
            ]
            product_recommendations = [
                available_products[product_id]
                for product_id in output.recommended_product_ids
            ]
            assistant_metadata = {
                "provider": provider_response.provider,
                "model": provider_response.model,
                "execution_mode": self.settings.llm_provider,
                "record_mode": (
                    self.settings.record_mode
                    if self.settings.llm_provider == "recorded"
                    else None
                ),
                "free_tier_only": self.settings.gemini_free_tier_only,
                "chat_mode": payload.mode,
                "selected_pet_id": output.selected_pet_id,
                "adoption_verdict": output.adoption_verdict,
                "adoption_summary": output.adoption_summary,
                "confidence": output.confidence,
                "missing_information": output.missing_information,
                "recommendations": [
                    {
                        "id": pet.id,
                        "name": pet.name,
                        "species": pet.species,
                        "breed": pet.breed,
                        "age": pet.age,
                        "gender": pet.gender,
                        "photo": pet.photo,
                        "short_description": pet.short_description,
                        "detailed_description": pet.detailed_description,
                        "status": pet.status,
                        "tags": pet.tags,
                    }
                    for pet in recommendations
                ],
                "product_recommendations": [
                    {
                        "id": product.id,
                        "title": product.title,
                        "category": product.category,
                        "price": product.price,
                        "in_stock": product.in_stock,
                        "description": product.description,
                    }
                    for product in product_recommendations
                ],
            }
            assistant_message = AIChatMessage(
                user_id=user_id,
                role="assistant",
                content=output.reply,
                metadata_json=json.dumps(assistant_metadata, ensure_ascii=False),
                request_id=request_id,
            )
            db.add(assistant_message)
            db.flush()
            if output.adoption_verdict and output.adoption_summary:
                db.add(AIChatMessage(
                    user_id=user_id,
                    role="notice",
                    content=f"Підсумок опитування для адміна: {output.adoption_verdict}. {output.adoption_summary}",
                    metadata_json=json.dumps({
                        "kind": "adoption_assessment",
                        "selected_pet_id": output.selected_pet_id or payload.selected_pet_id,
                        "verdict": output.adoption_verdict,
                        "summary": output.adoption_summary,
                    }, ensure_ascii=False),
                    request_id=request_id,
                ))
            response = ChatResponse(
                request_id=request_id,
                message=ChatMessageResponse(
                    id=assistant_message.id,
                    role="assistant",
                    content=assistant_message.content,
                    created_at=assistant_message.created_at,
                    metadata=assistant_metadata,
                ),
                recommendations=recommendations,
                product_recommendations=product_recommendations,
                provider=provider_response.provider,
                model=provider_response.model,
                confidence=output.confidence,
                missing_information=output.missing_information,
            )
            turn.status = "completed"
            turn.response_json = response.model_dump_json()
            db.commit()
            log_event(
                self.settings,
                request_id,
                "storage",
                "chat_messages_saved",
                user_id=user_id,
                message_count=2,
            )
            log_event(
                self.settings,
                request_id,
                "service",
                "chat_turn_completed",
                user_id=user_id,
                recommendation_count=len(recommendations),
                product_recommendation_count=len(product_recommendations),
                confidence=output.confidence,
            )
            return response
        except ProviderError as exc:
            db.rollback()
            self._mark_failed(db, user_id, payload.idempotency_key, request_id, message, exc)
            log_event(
                self.settings,
                request_id,
                "service",
                "chat_turn_failed",
                user_id=user_id,
                kind=exc.kind,
            )
            raise
        except Exception:
            db.rollback()
            self._mark_failed(db, user_id, payload.idempotency_key, request_id, message)
            raise

    @staticmethod
    def _mark_failed(db: Session, user_id: int, idempotency_key: str, request_id: str, message: str, exc: ProviderError | None = None) -> None:
        turn = (
            db.query(AIChatTurn)
            .filter_by(user_id=user_id, idempotency_key=idempotency_key)
            .first()
        )
        if turn:
            turn.status = "failed"
            turn.request_id = request_id
        db.add(AIChatMessage(
            user_id=user_id,
            role="user",
            content=message,
            request_id=request_id,
            idempotency_key=idempotency_key,
        ))
        error_text = exc.message if exc is not None else "Сталася внутрішня помилка AI-сервісу. Спробуйте ще раз пізніше."
        db.add(AIChatMessage(
            user_id=user_id,
            role="notice",
            content=f"Повідомлення збережено, але AI тимчасово не відповів. Причина: {error_text}",
            request_id=request_id,
            metadata_json=json.dumps({"kind": "chat_provider_error", "retryable": exc.retryable if exc else True}, ensure_ascii=False),
        ))
        db.commit()

    def _generate(
        self,
        db: Session,
        user_id: int,
        message: str,
        mode: str,
        selected_pet_id: int | None,
        request_id: str,
    ) -> tuple[
        ChatAssistantResult,
        dict[int, ChatPetRecommendation],
        dict[int, ChatProductRecommendation],
        ProviderResponse,
    ]:
        catalog = (
            db.query(Pet)
            .filter(Pet.status == "Шукає дім")
            .order_by(Pet.id)
            .all()
        )
        available_pets = {
            pet.id: ChatPetRecommendation(
                id=pet.id,
                name=pet.name,
                species=pet.species,
                age=pet.age,
                photo=pet.photo,
                short_description=pet.short_description,
            )
            for pet in catalog
        }
        products = db.query(Product).order_by(Product.id).all()
        review_stats = {
            row.product_id: {
                "avg_rating": round(float(row.avg_rating), 1),
                "reviews_count": int(row.reviews_count),
            }
            for row in (
                db.query(
                    ProductReview.product_id,
                    func.avg(ProductReview.rating).label("avg_rating"),
                    func.count(ProductReview.id).label("reviews_count"),
                )
                .filter(ProductReview.moderation_status == "published")
                .group_by(ProductReview.product_id)
                .all()
            )
        }
        available_products = {
            product.id: ChatProductRecommendation(
                id=product.id,
                title=product.title,
                category=product.category,
                price=product.price,
                in_stock=product.in_stock,
                description=product.description[:220],
            )
            for product in products
        }
        product_context = [
            {
                **product.model_dump(),
                **(review_stats.get(product.id) or {"avg_rating": None, "reviews_count": 0}),
            }
            for product in available_products.values()
        ]
        faq = json.loads(_FAQ_PATH.read_text(encoding="utf-8"))
        prompt = _PROMPT_PATH.read_text(encoding="utf-8")
        context = {
            "chat_mode": mode,
            "selected_pet_id": selected_pet_id,
            "selected_pet": next((pet.model_dump() for pet in catalog if pet.id == selected_pet_id), None),
            "faq_version": faq["version"],
            "faq": faq["entries"],
            "site_sections": _SITE_SECTIONS,
            "available_animals": [pet.model_dump() for pet in available_pets.values()],
            "products": product_context,
        }
        system_message = (
            f"{prompt}\n\nПЕРЕВІРЕНИЙ КОНТЕКСТ:\n"
            f"{json.dumps(context, ensure_ascii=False, separators=(',', ':'))}"
        )
        history = (
            db.query(AIChatMessage)
            .filter(
                AIChatMessage.user_id == user_id,
                AIChatMessage.role.in_(("user", "assistant")),
            )
            .order_by(AIChatMessage.id.desc())
            .limit(30)
            .all()
        )
        history.reverse()
        messages = [ProviderMessage(role="system", content=system_message)]
        messages.extend(
            ProviderMessage(role=row.role, content=redact_for_external_ai(row.content))
            for row in history
        )
        messages.append(ProviderMessage(role="user", content=redact_for_external_ai(message)))
        schema = ChatAssistantResult.model_json_schema()
        request = ProviderRequest(
            request_id=request_id,
            input=PrototypeInput(input_summary=redact_for_external_ai(message)),
            messages=messages,
            template_version="assistant-v1",
            task="chat",
            output_schema_name=_CHAT_SCHEMA_NAME,
            output_schema=schema,
            context_sources=[
                f"faq:{faq['version']}",
                f"animal_catalog:{len(available_pets)}",
                f"product_catalog:{len(available_products)}",
                "chat_history:last_30",
            ],
            context_sizes={
                "system_prompt": estimate_tokens(system_message),
                "chat_history": estimate_tokens("\n".join(item.content for item in messages[1:-1])),
                "user_input": estimate_tokens(message),
            },
            estimated_input_tokens=estimate_tokens("\n".join(item.content for item in messages)),
            generation_parameters={"temperature": 0.2, "max_tokens": 700},
        )
        response = self.gateway.evaluate(request)
        try:
            output = (
                ChatAssistantResult.model_validate_json(response.structured_output)
                if isinstance(response.structured_output, str)
                else ChatAssistantResult.model_validate(response.structured_output)
            )
        except ValidationError as exc:
            raise ProviderError(
                "invalid_output",
                "Асистент не зміг підготувати перевірену відповідь. Спробуйте ще раз.",
                status_code=502,
            ) from exc
        log_event(
            self.settings,
            request_id,
            "orchestration",
            "chat_response_validated",
            recommendation_count=len(output.recommended_pet_ids),
            product_recommendation_count=len(output.recommended_product_ids),
            confidence=output.confidence,
        )
        return output, available_pets, available_products, response
