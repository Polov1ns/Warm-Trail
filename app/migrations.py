from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine


_REVIEW_COLUMNS = {
    "idempotency_key": "VARCHAR(36)",
    "moderation_status": "VARCHAR(24) NOT NULL DEFAULT 'pending'",
    "moderation_reason": "TEXT",
    "sentiment": "VARCHAR(16)",
    "moderation_flags": "TEXT",
    "moderated_at": "DATETIME",
}


def migrate_review_table(engine: Engine) -> None:
    inspector = inspect(engine)
    if "product_reviews" not in inspector.get_table_names():
        return
    columns = {column["name"] for column in inspector.get_columns("product_reviews")}
    with engine.begin() as connection:
        for column_name, definition in _REVIEW_COLUMNS.items():
            if column_name not in columns:
                connection.execute(
                    text(f"ALTER TABLE product_reviews ADD COLUMN {column_name} {definition}")
                )
        product_id = next((column for column in inspector.get_columns("product_reviews") if column["name"] == "product_id"), None)
        if product_id and product_id.get("nullable") is False:
            connection.execute(text("PRAGMA foreign_keys=OFF"))
            connection.execute(text("ALTER TABLE product_reviews RENAME TO product_reviews_old"))
            connection.execute(text("""
                CREATE TABLE product_reviews (
                    id INTEGER NOT NULL PRIMARY KEY,
                    user_id INTEGER NOT NULL,
                    product_id INTEGER,
                    idempotency_key VARCHAR(36),
                    rating INTEGER NOT NULL,
                    text TEXT,
                    moderation_status VARCHAR(24) NOT NULL DEFAULT 'pending',
                    moderation_reason TEXT,
                    sentiment VARCHAR(16),
                    moderation_flags TEXT,
                    moderated_at DATETIME,
                    created_at DATETIME NOT NULL,
                    CONSTRAINT check_review_rating CHECK (rating >= 1 AND rating <= 5),
                    CONSTRAINT uq_review_user_idempotency UNIQUE (user_id, idempotency_key),
                    FOREIGN KEY(user_id) REFERENCES users (id),
                    FOREIGN KEY(product_id) REFERENCES products (id)
                )
            """))
            connection.execute(text("""
                INSERT INTO product_reviews
                (id, user_id, product_id, idempotency_key, rating, text, moderation_status,
                 moderation_reason, sentiment, moderation_flags, moderated_at, created_at)
                SELECT id, user_id, NULL, idempotency_key, rating, text, moderation_status,
                       moderation_reason, sentiment, moderation_flags, moderated_at, created_at
                FROM product_reviews_old
            """))
            connection.execute(text("DROP TABLE product_reviews_old"))
            connection.execute(text("PRAGMA foreign_keys=ON"))
        connection.execute(
            text(
                "CREATE UNIQUE INDEX IF NOT EXISTS uq_review_user_idempotency "
                "ON product_reviews (user_id, idempotency_key)"
            )
        )


def migrate_shelter_request_table(engine: Engine) -> None:
    inspector = inspect(engine)
    if "shelter_requests" not in inspector.get_table_names():
        return
    columns = {column["name"] for column in inspector.get_columns("shelter_requests")}
    if "pet_id" not in columns:
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE shelter_requests ADD COLUMN pet_id INTEGER"))
