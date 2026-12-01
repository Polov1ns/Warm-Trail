import hashlib
import json
import re
import time
from pathlib import Path

from app.providers.base import BaseProvider, ProviderError
from app.schemas import ProviderRequest, ProviderResponse
from app.settings import Settings


_FAILURE_ERRORS = {
    "timeout": ("Час очікування відповіді провайдера вичерпано.", True, 504),
    "rate_limit": ("Перевищено ліміт запитів провайдера.", True, 429),
    "unavailable": ("Провайдер тимчасово недоступний.", True, 503),
    "mid_stream": ("Потік відповіді провайдера перервано.", True, 502),
}

_TOXIC_TERMS = (
    "дурень",
    "ідіот",
    "тупий",
    "покидьок",
    "сволота",
    "вб'ю",
    "погроз",
    "ненавиджу вас",
    "сука",
    "бля",
    "хуй",
    "пізд",
)
_SPAM_TERMS = (
    "купи зараз",
    "промокод",
    "перехід за посиланням",
    "заробіток",
    "підписуйтесь",
    "t.me/",
)
_POSITIVE_TERMS = ("чудов", "відмін", "супер", "сподобав", "класн", "рекоменду", "дяку")
_NEGATIVE_TERMS = ("поган", "жахлив", "не сподоб", "розчар", "зіпсов", "смерд")


def _moderate_mock_review(review: dict) -> dict:
    review_text = review["review_text"].strip()
    normalized = re.sub(r"\s+", " ", review_text).casefold()
    signals = review.get("signals") or {}
    rating = review["rating"]

    flags: list[str] = []
    if "<script" in normalized or "javascript:" in normalized:
        flags.append("підозрілий/фішинговий текст")
    if "[link redacted]" in normalized or "http" in normalized:
        flags.append("посилання або прихована реклама")
    if any(term in normalized for term in _SPAM_TERMS):
        flags.append("рекламний спам")
    if any(term in normalized for term in _TOXIC_TERMS):
        flags.append("токсичність, образи або погрози")

    letters = re.findall(r"[a-zа-яіїєґ]", normalized)
    is_gibberish = bool(review_text) and (
        len(letters) < 3
        or bool(re.search(r"(.)\1{5,}", normalized))
        or normalized in {"qwerty", "asdf", "asdfgh", "йцукен", "test"}
    )
    if is_gibberish:
        flags.append("беззмістовний текст")

    topic_terms = ("притул", "тварин", "собак", "кіт", "кіш", "кот", "догляд", "ветерин", "координатор", "сервіс", "персонал", "допомог", "адопц", "ухаж", "їжа", "корм", "товар", "поган", "чудов", "гарн", "відгук")
    if review_text and len(normalized) >= 12 and not any(term in normalized for term in topic_terms):
        flags.append("відгук не стосується притулку, тварин або сервісу")

    suspicious = (
        signals.get("exact_duplicate_count", 0) > 0
        or signals.get("same_account_reviews_last_10m", 0) >= 3
    )
    if suspicious and not flags:
        flags.append("підозріла частота або дублікат відгуку")

    has_positive = any(term in normalized for term in _POSITIVE_TERMS)
    has_negative = any(term in normalized for term in _NEGATIVE_TERMS)
    if has_negative and not has_positive:
        sentiment = "negative"
    elif has_positive and not has_negative:
        sentiment = "positive"
    elif rating >= 4:
        sentiment = "positive"
    elif rating <= 2:
        sentiment = "negative"
    else:
        sentiment = "neutral"

    has_text = bool(review_text)
    mismatch = (rating <= 2 and has_positive and not has_negative) or (
        rating >= 4 and has_negative and not has_positive
    )

    if any(
        f in flags
        for f in (
            "посилання або прихована реклама",
            "рекламний спам",
            "токсичність, образи або погрози",
            "беззмістовний текст",
            "відгук не стосується притулку, тварин або сервісу",
            "підозрілий/фішинговий текст",
        )
    ):
        action = "reject"
        reason = f"Відгук відхилено: {', '.join(flags)}."
        notice = (
            f"Ваш відгук не опубліковано: {', '.join(flags)}. "
            "Якщо вважаєте це помилкою, зверніться до координатора."
        )
    elif suspicious:
        action = "reject"
        reason = "Відгук відхилено через підозрілий дублікат або надмірну частоту публікацій."
        notice = (
            "Ваш відгук не опубліковано через підозрілий дублікат або надмірну частоту публікацій. "
            "Якщо це ваша реальна думка, напишіть відгук іншими словами."
        )
    elif mismatch:
        action = "approve"
        reason = "Опубліковано; оцінка може не збігатися з текстом відгуку."
        notice = (
            "Ваш відгук опубліковано, але оцінка може не збігатися з текстом. "
            "Підкажіть, будь ласка, ви поставили саме ту оцінку, яку хотіли?"
        )
    elif not has_text:
        action = "approve"
        reason = "Опубліковано оцінку без текстового коментаря."
        notice = "Дякуємо за оцінку! За бажанням напишіть тут у чаті, що саме вам сподобалось або ні."
    else:
        action = "approve"
        reason = "Відгук відповідає правилам."
        notice = ""

    return {
        "action": action,
        "sentiment": sentiment,
        "reason": reason,
        "flags": flags,
        "rating_mismatch": mismatch,
        "needs_text": not has_text,
        "user_notice": notice,
    }


def _mock_chat_reply(request: ProviderRequest) -> dict:
    user_text = ""
    context_data: dict = {}
    conversation_messages: list[str] = []
    for msg in request.messages:
        if msg.role == "system" and "ПЕРЕВІРЕНИЙ КОНТЕКСТ:" in msg.content:
            raw_json = msg.content.split("ПЕРЕВІРЕНИЙ КОНТЕКСТ:", 1)[1].strip()
            try:
                context_data = json.loads(raw_json)
            except json.JSONDecodeError:
                context_data = {}
        elif msg.role == "user":
            user_text = msg.content
            conversation_messages.append(msg.content)

    conversation_text = " ".join(conversation_messages).casefold()
    normalized = user_text.casefold()
    animals = context_data.get("available_animals") or []
    products = context_data.get("products") or []
    sections = context_data.get("site_sections") or []
    chat_mode = context_data.get("chat_mode", "shelter")
    selected_pet = context_data.get("selected_pet")

    if chat_mode == "matching" and selected_pet:
        user_answers = [msg.content for msg in request.messages if msg.role == "user"]
        step = len(user_answers)
        pet_name = selected_pet.get("name", "обрану тварину")
        questions = [
            f"У яких умовах плануєте утримувати {pet_name}: квартира чи приватний будинок?",
            "Чи є досвід догляду за тваринами та скільки часу щодня можете приділяти їм?",
            "Кого ще проживає у вашому домі, чи є діти чи інші тварини?",
            "Як виглядає ваш щоденний графік, чи готові ви до регулярних ветеринарних витрат?",
        ]
        if step <= len(questions):
            return {
                "reply": questions[step - 1],
                "recommended_pet_ids": [selected_pet["id"]],
                "recommended_product_ids": [],
                "missing_information": ["відповідь на поточне питання"],
                "confidence": "medium",
                "selected_pet_id": selected_pet["id"],
            }
        answers_text = " ".join(user_answers)
        verdict = "так" if any(word in answers_text.casefold() for word in ("є досвід", "можу", "готов", "квартира", "будинок")) else "з умовами"
        summary = f"Користувач обрав {pet_name}. Відповіді: обговорені умови проживання, досвід, час догляду, домогосподарство й графік. Адміністратор має перевірити фінансову готовність і можливість ветеринарного догляду."
        return {
            "reply": f"Підсумок для адміна: {verdict}. {summary}",
            "recommended_pet_ids": [selected_pet["id"]],
            "recommended_product_ids": [],
            "missing_information": [],
            "confidence": "high",
            "selected_pet_id": selected_pet["id"],
            "adoption_verdict": verdict,
            "adoption_summary": summary,
        }

    if any(word in normalized for word in ("товар", "корм", "іграш", "лежак", "ціна", "купити", "магазин", "повідець", "ласощ", "кігтеточ")):
        matched_products = [
            p for p in products
            if any(
                token in f"{p.get('title', '')} {p.get('category', '')} {p.get('description', '')}".casefold()
                for token in normalized.split()
                if len(token) >= 3
            )
        ]
        chosen = (matched_products or products)[:3]
        if chosen:
            summary = "; ".join(
                f"{p['title']} ({p['price']} грн, {'в наявності' if p['in_stock'] else 'немає в наявності'})"
                for p in chosen
            )
            return {
                "reply": f"Ось товари з каталогу притулку, які можуть вам підійти: {summary}.",
                "recommended_pet_ids": [],
                "recommended_product_ids": [p["id"] for p in chosen],
                "missing_information": [],
                "confidence": "high" if matched_products else "medium",
            }
        return {
            "reply": "Наразі в каталозі товарів немає позицій за цим запитом.",
            "recommended_pet_ids": [],
            "recommended_product_ids": [],
            "missing_information": [],
            "confidence": "medium",
        }

    if chat_mode == "matching" and not selected_pet:
        has_housing = any(word in conversation_text for word in ("квартир", "будин", "дім"))
        has_care = any(word in conversation_text for word in ("годин", "час", "догляд", "активн", "спокій"))
        has_experience = any(word in conversation_text for word in ("досвід", "утрим", "раніше", "перша тварина", "жив"))
        if has_housing and has_care and has_experience:
            want_cat = any(word in conversation_text for word in ("кіт", "кішк", "котик", "котів"))
            want_dog = any(word in conversation_text for word in ("собак", "пес", "пса"))
            wants_quiet = any(word in conversation_text for word in ("спокійн", "тих", "невибаглив"))
            matched_pets = []
            for pet in animals:
                species = pet.get("species", "").casefold()
                description = f"{pet.get('short_description', '')} {pet.get('detailed_description', '')}".casefold()
                if want_cat and "кі" not in species:
                    continue
                if want_dog and "собак" not in species:
                    continue
                if wants_quiet and "актив" in description and "спокій" not in description:
                    continue
                matched_pets.append(pet)
            chosen = (matched_pets or animals)[:3]
            if chosen:
                names = ", ".join(f"{pet['name']} ({pet['species']}, {pet['age']})" for pet in chosen)
                return {
                    "reply": f"За вже наданими даними сумісність оцінюю як високий потенціал. З актуального каталогу рекомендую: {names}. Причина: обрані тварини відповідають наявним умови проживання та рівню часу на догляд. Якщо назвати головний недолік у графіку або наявність інших тварин, можу звузити вибір точніше.",
                    "recommended_pet_ids": [pet["id"] for pet in chosen],
                    "recommended_product_ids": [],
                    "missing_information": [],
                    "confidence": "high",
                }
        missing = []
        if not has_housing:
            missing.append("умови проживання")
        if not has_care:
            missing.append("час і рівень активності для догляду")
        if not has_experience:
            missing.append("досвід утримання тварин")
        question = {
            "умови проживання": "У яких саме умовах мешкаєте: квартира чи будинок, є чи ні доступ до двору?",
            "час і рівень активності для догляду": "Скільки часу щодня можете приділяти догляду й наскільки активний ваш ритм життя?",
            "досвід утримання тварин": "Який досвід утримання тварин у вас є, або це ваша перша тварина?",
        }[missing[0]]
        return {
            "reply": question,
            "recommended_pet_ids": [],
            "recommended_product_ids": [],
            "missing_information": missing,
            "confidence": "low",
        }

    if any(word in normalized for word in ("собак", "пес", "кіт", "кішк", "котик", "тварин", "квартир", "будин", "дім", "діт", "підібра")):
        want_cat = any(w in normalized for w in ("кіт", "кішк", "котик"))
        want_dog = any(w in normalized for w in ("собак", "пес"))
        want_apt = "квартир" in normalized
        matched_pets = []
        for pet in animals:
            species = pet.get("species", "").casefold()
            desc = pet.get("short_description", "").casefold()
            if want_cat and "кі" not in species:
                continue
            if want_dog and "собак" not in species:
                continue
            if want_apt and "приватний будинок" in desc:
                continue
            matched_pets.append(pet)
        chosen_pets = (matched_pets or animals)[:3]
        if chosen_pets:
            names = ", ".join(f"{p['name']} ({p['species']}, {p['age']})" for p in chosen_pets)
            return {
                "reply": f"З актуального каталогу «Шукає дім» зверніть увагу на: {names}. Якщо уточните ваш графік та наявність дітей чи інших тварин, звужу рекомендацію.",
                "recommended_pet_ids": [p["id"] for p in chosen_pets],
                "recommended_product_ids": [],
                "missing_information": [] if matched_pets else ["умови житла", "графік"],
                "confidence": "high" if matched_pets else "medium",
            }

    if any(word in normalized for word in ("кабінет", "заявк", "розділ", "сторінк", "сайт", "навігац", "відгук")):
        nav = "; ".join(f"{s['name']} ({s['path']}): {s['purpose']}" for s in sections)
        return {
            "reply": f"На сайті доступні такі розділи: {nav}. Щоб подати заявку або відстежувати статус, перейдіть у «Особистий кабінет» (/dashboard).",
            "recommended_pet_ids": [],
            "recommended_product_ids": [],
            "missing_information": [],
            "confidence": "high",
        }

    if any(word in normalized for word in ("графік роботи", "адреса", "телефон", "годин", "доставк")):
        return {
            "reply": "Точного графіка роботи, адреси чи умов доставки немає в доступних даних системи. Уточніть це, будь ласка, у координатора притулку.",
            "recommended_pet_ids": [],
            "recommended_product_ids": [],
            "missing_information": ["контакти координатора"],
            "confidence": "medium",
        }

    return {
        "reply": "Я допоможу підібрати підопічного, знайти товари в магазині притулку або зорієнтуватися на сайті. Уточніть, будь ласка: ви шукаєте тварину, товар чи інформацію про роботу притулку?",
        "recommended_pet_ids": [],
        "recommended_product_ids": [],
        "missing_information": ["мета звернення"],
        "confidence": "low",
    }


class MockProvider(BaseProvider):
    def __init__(self, settings: Settings):
        self.settings = settings
        cases_path = Path(__file__).resolve().parents[2] / "eval" / "cases.json"
        with cases_path.open(encoding="utf-8") as cases_file:
            self.cases = {case["id"]: case["structured_output"] for case in json.load(cases_file)}

    def _should_fail(self, request: ProviderRequest) -> bool:
        rate = self.settings.mock_failure_rate
        if rate <= 0 or not self.settings.mock_failure_kind:
            return False
        stable_key = request.input.case_id or request.input.input_summary
        value = int(hashlib.sha256(stable_key.encode("utf-8")).hexdigest()[:16], 16) / 0xFFFFFFFFFFFFFFFF
        return value < rate

    def evaluate(self, request: ProviderRequest) -> ProviderResponse:
        started = time.monotonic()
        if self.settings.mock_delay_ms:
            time.sleep(self.settings.mock_delay_ms / 1000)
        if self._should_fail(request):
            kind = self.settings.mock_failure_kind
            if kind == "invalid_json":
                output = '{"invalid-json":'
            else:
                message, retryable, status_code = _FAILURE_ERRORS[kind]
                raise ProviderError(kind, message, retryable, status_code)
        elif request.task == "chat":
            output = _mock_chat_reply(request)
        elif request.task == "review_moderation":
            review = json.loads(request.input.input_summary)
            output = _moderate_mock_review(review)
        elif request.input.case_id:
            output = self.cases.get(request.input.case_id)
            if output is None:
                raise ProviderError(
                    "case_not_found",
                    f"Еталонний сценарій '{request.input.case_id}' не знайдено.",
                    status_code=404,
                )
        else:
            output = {
                "compatibility_verdict": "conditional",
                "recommended_pet_species": "Кішка або спокійний собака",
                "risk_flags": ["потрібне уточнення індивідуальних умов"],
                "summary": "Потрібна додаткова розмова з координатором для перевірки умов.",
                "data_sufficient": True,
                "missing_information": [],
            }

        return ProviderResponse(
            provider="mock",
            model=self.settings.llm_model,
            structured_output=output,
            elapsed_ms=round((time.monotonic() - started) * 1000),
        )
