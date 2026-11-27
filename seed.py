from sqlalchemy.orm import Session
from models import User, Pet, Product, ShelterRequest
from auth import hash_password


def seed_database(db: Session):
    if db.query(User).count() == 0:
        admin = User(
            name="Олена Ковальчук",
            email="admin@warmtrail.ua",
            password_hash=hash_password("Admin123!"),
            phone="+380671112233",
            role="admin",
        )
        user = User(
            name="Андрій Мельник",
            email="user@warmtrail.ua",
            password_hash=hash_password("User123!"),
            phone="+380504445566",
            role="user",
        )
        db.add_all([admin, user])
        db.commit()
        db.refresh(user)

        req = ShelterRequest(
            user_id=user.id,
            pet_name="Сніжок",
            species="Кіт",
            breed="Британський метис",
            age="2 роки",
            gender="Хлопчик",
            health_status="Здоровий, оброблений від паразитів, щеплений",
            photo="https://images.unsplash.com/photo-1518791841217-8f162f1e1131?auto=format&fit=crop&w=800&q=80",
            reason="Тривале відрядження за кордон без можливості забрати тварину з собою",
            status="На розгляді",
        )
        db.add(req)
        db.commit()

    if db.query(Pet).count() == 0:
        pets = [
            Pet(
                name="Рекс",
                species="Собака",
                breed="Німецька вівчарка",
                age="3 роки",
                gender="Хлопчик",
                short_description="Розумний, активний пес, який любить довгі прогулянки та простір.",
                detailed_description="Рекс має врівноважений характер, знає базові команди та чудово підійде для приватного будинку з огородженим двором. Вакцинований та чіпований.",
                photo="https://images.unsplash.com/photo-1589941013453-ec89f33b5e95?auto=format&fit=crop&w=800&q=80",
                status="Шукає дім",
                tags="активний, великий, приватний будинок, охоронець, знає команди",
            ),
            Pet(
                name="Бусинка",
                species="Кішка",
                breed="Європейська короткошерста",
                age="1.5 року",
                gender="Дівчинка",
                short_description="Ніжна муркотлива кішка, ідеальна для затишної квартири.",
                detailed_description="Бусинка швидко звикає до нових людей, привчена до лотка та кігтеточки. Спокійно переносить самотність протягом робочого дня.",
                photo="https://images.unsplash.com/photo-1514888286974-6c03e2ca1dba?auto=format&fit=crop&w=800&q=80",
                status="Шукає дім",
                tags="квартира, спокійна, лагідна, до лотка привчена",
            ),
            Pet(
                name="Чарлі",
                species="Собака",
                breed="Метис ретривера",
                age="4 роки",
                gender="Хлопчик",
                short_description="Дружній міський компаньйон, обожнює прогулянки парком.",
                detailed_description="Чарлі чудово ладнає з дітьми та іншими собаками. Не гавкає без причини, спокійно поводиться у квартирі між прогулянками.",
                photo="https://images.unsplash.com/photo-1543466835-00a7907e9de1?auto=format&fit=crop&w=800&q=80",
                status="Шукає дім",
                tags="квартира, дружній, діти, середній розмір, спокійний",
            ),
            Pet(
                name="Луна",
                species="Собака",
                breed="Сибірський хаскі",
                age="2 роки",
                gender="Дівчинка",
                short_description="Енергійна красуня з блакитними очима для активних людей.",
                detailed_description="Луні потрібні інтенсивні фізичні навантаження, біг або тривалі походи. Рекомендується власникам з досвідом утримання їздових порід.",
                photo="https://images.unsplash.com/photo-1537151608828-ea2b11777ee8?auto=format&fit=crop&w=800&q=80",
                status="Під питанням",
                tags="дуже активна, потрібен досвід, велика, пробіжки",
            ),
            Pet(
                name="Маркіз",
                species="Кіт",
                breed="Шотландський прямовухий",
                age="3 роки",
                gender="Хлопчик",
                short_description="Солідний та спокійний кіт, який цінує тишу і комфорт.",
                detailed_description="Маркіз уже знайшов нову люблячу сім'ю та переїхав у квартиру в Києві. Почувається чудово.",
                photo="https://images.unsplash.com/photo-1573865526739-10659fec78a5?auto=format&fit=crop&w=800&q=80",
                status="Знайшов дім",
                tags="квартира, спокійний, дорослий кіт",
            ),
            Pet(
                name="Берта",
                species="Собака",
                breed="Дворняжка",
                age="5 років",
                gender="Дівчинка",
                short_description="Віддана та чуйна собака, яка стане найкращим другом родини.",
                detailed_description="Берта пройшла курс реабілітації після вулиці, зараз повністю здорова. Потребує трохи часу на адаптацію в новому домі.",
                photo="https://images.unsplash.com/photo-1587300003388-59208cc962cb?auto=format&fit=crop&w=800&q=80",
                status="Шукає дім",
                tags="віддана, адаптація, середній розмір, спокійна",
            ),
            Pet(
                name="Рудик",
                species="Кіт",
                breed="Безпородний",
                age="8 місяців",
                gender="Хлопчик",
                short_description="Грайливе руде кошеня-підліток із невичерпним запасом позитиву.",
                detailed_description="Рудик любить інтерактивні іграшки, добре контактує з іншими котами. Здоровий, кастрований, щеплений.",
                photo="https://images.unsplash.com/photo-1574158622682-e40e69881006?auto=format&fit=crop&w=800&q=80",
                status="Шукає дім",
                tags="грайливий, кошеня, квартира, дружній до котів",
            ),
            Pet(
                name="Арчі",
                species="Собака",
                breed="Бігль метис",
                age="2.5 роки",
                gender="Хлопчик",
                short_description="Веселий та допитливий пес для сім'ї, яка любить природу.",
                detailed_description="Арчі вже заброньований родиною, проходять фінальні знайомства перед переїздом додому.",
                photo="https://images.unsplash.com/photo-1505628346881-b72b27e84530?auto=format&fit=crop&w=800&q=80",
                status="Під питанням",
                tags="активний, допитливий, середній розмір",
            ),
            Pet(
                name="Грейсі",
                species="Кішка",
                breed="Російська блакитна метис",
                age="4 роки",
                gender="Дівчинка",
                short_description="Витончена кішка з оксамитовою шерстю та м'яким характером.",
                detailed_description="Грейсі вже знайшла своїх господарів і живе в затишному будинку.",
                photo="https://images.unsplash.com/photo-1513245543132-31f507417b26?auto=format&fit=crop&w=800&q=80",
                status="Знайшов дім",
                tags="спокійна, квартира, лагідна",
            ),
        ]
        db.add_all(pets)
        db.commit()

    if db.query(Product).count() == 0:
        products = [
            Product(
                title="Сухий корм для дорослих собак (5 кг)",
                category="Харчування",
                description="Повнораціонний корм із куркою та рисом для середніх і великих порід. 20% прибутку йде на харчування підопічних притулку.",
                price=680.0,
                photo="https://images.unsplash.com/photo-1589924691995-400dc9ecc119?auto=format&fit=crop&w=800&q=80",
                in_stock=True,
            ),
            Product(
                title="Корм преміум для стерилізованих котів (2 кг)",
                category="Харчування",
                description="Збалансований склад для підтримки здоров'я сечовидільної системи та блискучої шерсті.",
                price=490.0,
                photo="https://images.unsplash.com/photo-1623387641068-1e71688e5945?auto=format&fit=crop&w=800&q=80",
                in_stock=True,
            ),
            Product(
                title="Комкующийся наповнювач для лотка (10 л)",
                category="Гігієна",
                description="Натуральний бентонітовий наповнювач без пилу, миттєво блокує запахи.",
                price=320.0,
                photo="https://images.unsplash.com/photo-1545249390-6bdfa286032f?auto=format&fit=crop&w=800&q=80",
                in_stock=True,
            ),
            Product(
                title="Подвійна керамічна миска на бамбуковій підставці",
                category="Аксесуари",
                description="Стійка конструкція для води та корму, легко миється та не ковзає по підлозі.",
                price=450.0,
                photo="https://images.unsplash.com/photo-1601758124510-52d02ddb7cbd?auto=format&fit=crop&w=800&q=80",
                in_stock=True,
            ),
            Product(
                title="Ортопедична лежанка для собак і котів (70×55 см)",
                category="Відпочинок",
                description="М'який знімний чохол, що переться в машинці, та наповнювач з ефектом пам'яті.",
                price=890.0,
                photo="https://images.unsplash.com/photo-1591946614720-90a587da4a36?auto=format&fit=crop&w=800&q=80",
                in_stock=True,
            ),
            Product(
                title="Міцний повідець-рулетка (5 м, до 25 кг)",
                category="Амуніція",
                description="Надійний гальмівний механізм та прогумована ручка для комфортних щоденних прогулянок.",
                price=540.0,
                photo="https://images.unsplash.com/photo-1576201836106-db1758fd1c97?auto=format&fit=crop&w=800&q=80",
                in_stock=True,
            ),
            Product(
                title="Кігтеточка-стовпчик із сизалю з іграшкою",
                category="Іграшки",
                description="Допомагає зберегти меблі цілими та задовольняє природну потребу кота точити кігті.",
                price=590.0,
                photo="https://images.unsplash.com/photo-1545249390-6bdfa286032f?auto=format&fit=crop&w=800&q=80",
                in_stock=False,
            ),
        ]
        db.add_all(products)
        db.commit()