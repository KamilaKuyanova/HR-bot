"""
Questions data for HR screening bot - AI-first screening questions
"""

SCREENING_QUESTIONS = [
    {
        "id": 1,
        "question": "Опишите конкретный AI/ML проект, над которым вы работали. Какую задачу решали и какой результат получили?",
        "type": "text"
    },
    {
        "id": 2,
        "question": "Приведите пример сложного промпта, который вы создавали для LLM (GPT/Claude и т.д.). Что было сложного и как вы это решили?",
        "type": "text"
    },
    {
        "id": 3,
        "question": "Опишите ситуацию, когда AI модель дала неверный результат. Как вы это обнаружили и что сделали?",
        "type": "text"
    },
    {
        "id": 4,
        "question": "Пришлите ссылку на ваш AI проект: GitHub репозиторий, демо, видео или пост с результатами работы. Опишите, что там показано.",
        "type": "text"
    },
    {
        "id": 5,
        "question": "Как вы оцениваете качество работы AI модели? Какие метрики или методы используете?",
        "type": "text"
    },
    {
        "id": 6,
        "question": "С какими ограничениями AI вы сталкивались в реальных проектах? Как вы их обходили или компенсировали?",
        "type": "text"
    }
]


def get_question_by_id(question_id: int) -> dict | None:
    """Get question by ID"""
    for question in SCREENING_QUESTIONS:
        if question["id"] == question_id:
            return question
    return None


def get_all_questions() -> list:
    """Get all questions"""
    return SCREENING_QUESTIONS
