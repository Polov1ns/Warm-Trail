from app.schemas import ChatInput, PrototypeInput, ReviewSubmission, UIContract


def build_ui_contract() -> UIContract:
    prototype_schema = PrototypeInput.model_json_schema()
    chat_schema = ChatInput.model_json_schema()
    review_schema = ReviewSubmission.model_json_schema()
    return UIContract(
        prototype_input_max_length=prototype_schema["properties"]["input_summary"]["maxLength"],
        chat_message_max_length=chat_schema["properties"]["message"]["maxLength"],
        review_text_max_length=review_schema["properties"]["text"]["maxLength"],
    )
