from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine


_REVIEW_COLUMNS = {
    "idempotency_key": "VARCHAR(36)",
    "moderation_status": "VARCHAR(24) NOT NULL DEFAULT 'published'",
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
        connection.execute(
            text(
                "CREATE UNIQUE INDEX IF NOT EXISTS uq_review_user_idempotency "
                "ON product_reviews (user_id, idempotency_key)"
            )
        )
