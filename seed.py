from sqlalchemy.orm import Session
from sqlalchemy.orm import Session
from models import User, Pet, Product, ProductReview, ShelterRequest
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

    additional_pets = [
        Pet(
            name="Мія",
            species="Кішка",
            breed="Європейська короткошерста",
            age="2 роки",
            gender="Дівчинка",
            short_description="Тиха й лагідна кішка, яка любить сонячні підвіконня.",
            detailed_description="Мія швидко звикає до спокійного оточення, привчена до лотка та шукає дім без метушні.",
            photo="https://images.unsplash.com/photo-1495360010541-f48722b34f7d?auto=format&fit=crop&w=800&q=80",
            status="Шукає дім",
            tags="квартира, лагідна, спокійна",
        ),
        Pet(
            name="Фокс",
            species="Собака",
            breed="Метис",
            age="1 рік",
            gender="Хлопчик",
            short_description="Допитливий молодий пес, готовий досліджувати світ разом із вами.",
            detailed_description="Фокс дружній, охоче навчається та потребує щоденних прогулянок і терплячого наставника.",
            photo="https://images.unsplash.com/photo-1552053831-71594a27632d?auto=format&fit=crop&w=800&q=80",
            status="Шукає дім",
            tags="молодий, активний, навчання",
        ),
        Pet(
            name="Плюш",
            species="Кіт",
            breed="Метис",
            age="5 років",
            gender="Хлопчик",
            short_description="Врівноважений компаньйон, який цінує затишок і людську увагу.",
            detailed_description="Плюш спокійно поводиться вдома, любить ласку та стане добрим другом для тихої родини.",
            photo="https://images.unsplash.com/photo-1519052537078-e6302a4968d4?auto=format&fit=crop&w=800&q=80",
            status="Шукає дім",
            tags="спокійний, дорослий, квартира",
        ),
        Pet(
            name="Лада",
            species="Собака",
            breed="Метис спанієля",
            age="3 роки",
            gender="Дівчинка",
            short_description="Доброзичлива собака, яка обожнює прогулянки та спілкування.",
            detailed_description="Лада добре контактує з людьми, знає повідець і буде щаслива у родині, що має час на прогулянки.",
            photo="https://images.unsplash.com/photo-1517849845537-4d257902454a?auto=format&fit=crop&w=800&q=80",
            status="Шукає дім",
            tags="дружня, прогулянки, середній розмір",
        ),
        Pet(
            name="Марта",
            species="Кішка",
            breed="Британська метис",
            age="4 роки",
            gender="Дівчинка",
            short_description="Спокійна сіра красуня, яка любить тихі вечори та м'який плед.",
            detailed_description="Марта стерилізована, вакцинована та привчена до лотка. Ідеально підійде для спокійної родини або людини, що працює з дому.",
            photo="https://images.unsplash.com/photo-1511044568932-338cba0ad803?auto=format&fit=crop&w=800&q=80",
            status="Шукає дім",
            tags="квартира, спокійна, лагідна, доросла",
        ),
        Pet(
            name="Оскар",
            species="Собака",
            breed="Лабрадор метис",
            age="6 років",
            gender="Хлопчик",
            short_description="Мудрий і добродушний пес, який чудово ладнає з дітьми.",
            detailed_description="Оскар знає базові команди, спокійно ходить на повідці й обожнює неквапливі прогулянки парком. Повністю здоровий та чіпований.",
            photo="https://images.unsplash.com/photo-1534361960057-19889db9621e?auto=format&fit=crop&w=800&q=80",
            status="Шукає дім",
            tags="діти, спокійний, дружній, повідець",
        ),
        Pet(
            name="Сімба",
            species="Кіт",
            breed="Мейн-кун метис",
            age="2 роки",
            gender="Хлопчик",
            short_description="Пухнастий харизматичний красень із ніжним голосом.",
            detailed_description="Сімба дуже контактний, любить високі полиці та кігтеточки, добре уживається з іншими спокійними котами.",
            photo="https://images.unsplash.com/photo-1533738363-b7f9aef128ce?auto=format&fit=crop&w=800&q=80",
            status="Шукає дім",
            tags="пухнастий, грайливий, квартира, контактний",
        ),
        Pet(
            name="Боня",
            species="Собака",
            breed="Джек-рассел метис",
            age="1.5 року",
            gender="Дівчинка",
            short_description="Маленький енергійний клубок радості для активних прогулянок.",
            detailed_description="Боня важить лише 7 кг, легко пристосується до квартири за умови активних ігор та прогулянок двічі на день.",
            photo="https://images.unsplash.com/photo-1548199973-03cce0bbc87b?auto=format&fit=crop&w=800&q=80",
            status="Шукає дім",
            tags="маленька, активна, квартира, весела",
        ),
        Pet(
            name="Джек",
            species="Собака",
            breed="Тер'єр метис",
            age="7 місяців",
            gender="Хлопчик",
            short_description="Кумедне цуценя з м'якою бородою, яке швидко вчить нові трюки.",
            detailed_description="Джек уже отримав перші щеплення, активно соціалізується й шукає терплячих господарів для спільного зростання.",
            photo="https://images.unsplash.com/photo-1583511655857-d19b40a7a54e?auto=format&fit=crop&w=800&q=80",
            status="Шукає дім",
            tags="цуценя, навчання, активний, дружній",
        ),
        Pet(
            name="Сніжана",
            species="Кішка",
            breed="Ангорський метис",
            age="3 роки",
            gender="Дівчинка",
            short_description="Білосніжна кішка з бурштиновими очима, яка обожнює турботу.",
            detailed_description="Сніжана полюбляє спокій, охайно користується лотком і завжди зустрічає господарів біля дверей.",
            photo="https://images.unsplash.com/photo-1526336024174-e58f5cdd8e13?auto=format&fit=crop&w=800&q=80",
            status="Шукає дім",
            tags="біла, лагідна, квартира, охайна",
        ),
    ]
    existing_pet_names = {
        row[0]
        for row in db.query(Pet.name).filter(Pet.name.in_([pet.name for pet in additional_pets])).all()
    }
    new_pets = [pet for pet in additional_pets if pet.name not in existing_pet_names]
    if new_pets:
        db.add_all(new_pets)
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
                title="Комкувальний наповнювач для лотка (10 л)",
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

    additional_products = [
        Product(
            title="Натуральні ласощі для собак (індичка, 200 г)",
            category="Ласощі",
            description="Сушені шматочки філе індички без барвників і консервантів — ідеально для тренувань та заохочення.",
            price=210.0,
            photo="https://images.unsplash.com/photo-1568640347023-a616a30bc3bd?auto=format&fit=crop&w=800&q=80",
            in_stock=True,
        ),
        Product(
            title="Інтерактивна вудка-дражнилка з пір'ям",
            category="Іграшки",
            description="Легка телескопічна вудка з безпечними натуральними пір'їнками для активних ігор із котом.",
            price=175.0,
            photo="https://images.unsplash.com/photo-1518791841217-8f162f1e1131?auto=format&fit=crop&w=800&q=80",
            in_stock=True,
        ),
        Product(
            title="Делікатний шампунь для чутливої шкіри (300 мл)",
            category="Догляд",
            description="М'який гіпоалергенний засіб із ромашкою та алое для собак і котів після прогулянок.",
            price=280.0,
            photo="https://images.unsplash.com/photo-1583337130417-3346a1be7dee?auto=format&fit=crop&w=800&q=80",
            in_stock=True,
        ),
        Product(
            title="Переноска з вентиляцією для котів та малих собак",
            category="Аксесуари",
            description="Міцний корпус, надійний замок дверцят і зручна ручка для безпечних поїздок до ветеринара.",
            price=760.0,
            photo="https://images.unsplash.com/photo-1541781774459-bb2af2f05b55?auto=format&fit=crop&w=800&q=80",
            in_stock=True,
        ),
        Product(
            title="Шкіряний нашийник із гравіюванням адресника",
            category="Амуніція",
            description="М'яка натуральна шкіра та металева табличка з контактами для безпеки улюбленця.",
            price=390.0,
            photo="https://images.unsplash.com/photo-1587300003388-59208cc962cb?auto=format&fit=crop&w=800&q=80",
            in_stock=True,
        ),
        Product(
            title="Вологий корм-мус для кошенят (набір 6×85 г)",
            category="Харчування",
            description="Ніжна текстура з лососем та вітамінами для легкого переходу на самостійне харчування.",
            price=340.0,
            photo="https://images.unsplash.com/photo-1574158622682-e40e69881006?auto=format&fit=crop&w=800&q=80",
            in_stock=True,
        ),
    ]
    existing_product_titles = {
        row[0]
        for row in db.query(Product.title).filter(Product.title.in_([p.title for p in additional_products])).all()
    }
    new_products = [p for p in additional_products if p.title not in existing_product_titles]
    if new_products:
        db.add_all(new_products)
        db.commit()

    if db.query(ProductReview).count() == 0:
        reviewer_specs = [
            ("Оксана Савченко", "oksana@warmtrail.ua"),
            ("Ігор Бондаренко", "ihor@warmtrail.ua"),
            ("Наталія Ткаченко", "natalia@warmtrail.ua"),
            ("Максим Гриценко", "maksym@warmtrail.ua"),
        ]
        reviewers = {}
        for r_name, r_email in reviewer_specs:
            existing_user = db.query(User).filter(User.email == r_email).first()
            if not existing_user:
                existing_user = User(
                    name=r_name,
                    email=r_email,
                    password_hash=hash_password("Reviewer123!"),
                    role="user",
                )
                db.add(existing_user)
                db.commit()
                db.refresh(existing_user)
            reviewers[r_email] = existing_user

        all_products = {p.title: p for p in db.query(Product).all()}
        seeded_reviews = [
            ("oksana@warmtrail.ua", "Сухий корм для дорослих собак (5 кг)", 5, "Наш пес із задоволенням їсть уже другий місяць, шерсть стала помітно блискучішою. Приємно, що частина коштів допомагає притулку.", "positive"),
            ("ihor@warmtrail.ua", "Корм преміум для стерилізованих котів (2 кг)", 5, "Кішка дуже вибаглива, але цей корм підійшов одразу. Зручне пакування із зіп-замком.", "positive"),
            ("natalia@warmtrail.ua", "Ортопедична лежанка для собак і котів (70×55 см)", 5, "Дуже м'яка й тримає форму. Чохол легко знімається і переться без втрати вигляду.", "positive"),
            ("maksym@warmtrail.ua", "Міцний повідець-рулетка (5 м, до 25 кг)", 4, "Зручна ручка і плавний стоп-механізм. Для активних вечірніх прогулянок те, що треба.", "positive"),
            ("oksana@warmtrail.ua", "Подвійна керамічна миска на бамбуковій підставці", 5, "Стильно виглядає на кухні й не їздить по плитці, коли собака їсть.", "positive"),
            ("natalia@warmtrail.ua", "Натуральні ласощі для собак (індичка, 200 г)", 5, "Використовуємо на заняттях із кінологом — собака слухається з першого разу.", "positive"),
            ("ihor@warmtrail.ua", "Комкувальний наповнювач для лотка (10 л)", 4, "Добре тримає запах і майже не розноситься лапами по квартирі.", "positive"),
            ("maksym@warmtrail.ua", "Делікатний шампунь для чутливої шкіри (300 мл)", 5, "Після дощової прогулянки легко змиває бруд, не викликає подразнень і має легкий аромат.", "positive"),
        ]
        for r_email, prod_title, rating, text, sentiment in seeded_reviews:
            prod = all_products.get(prod_title)
            usr = reviewers.get(r_email)
            if prod and usr:
                db.add(
                    ProductReview(
                        user_id=usr.id,
                        product_id=prod.id,
                        rating=rating,
                        text=text,
                        moderation_status="published",
                        moderation_reason="Відгук відповідає правилам.",
                        sentiment=sentiment,
                    )
                )
        db.commit()

    extra_review_specs = [
        ("oksana@warmtrail.ua", "Інтерактивна вудка-дражнилка з пір'ям", 5, "Кішка грається щодня: іграшка легка, а пір'я міцно закріплені."),
        ("ihor@warmtrail.ua", "Переноска з вентиляцією для котів та малих собак", 4, "Зручно носити до клініки, замок надійний і оглядова зона зручна."),
        ("natalia@warmtrail.ua", "Вологий корм-мус для кошенят (набір 6×85 г)", 5, "Кошеня охоче їсть невеликі порції; текстура ніжна, без запаху консервантів."),
        ("maksym@warmtrail.ua", "Шкіряний нашийник із гравіюванням адресника", 5, "Шкіра м'яка, але виглядає міцною. Адресник зручно читати."),
    ]
    all_products = {p.title: p for p in db.query(Product).all()}
    for r_email, prod_title, rating, text in extra_review_specs:
        user = db.query(User).filter(User.email == r_email).first()
        product = all_products.get(prod_title)
        if not user or not product:
            continue
        exists = db.query(ProductReview).filter(
            ProductReview.user_id == user.id,
            ProductReview.product_id == product.id,
            ProductReview.text == text,
        ).first()
        if not exists:
            db.add(ProductReview(
                user_id=user.id,
                product_id=product.id,
                rating=rating,
                text=text,
                moderation_status="published",
                moderation_reason="Відгук відповідає правилам.",
                sentiment="positive",
            ))
    db.commit()