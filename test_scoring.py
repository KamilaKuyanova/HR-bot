"""Quick test script to verify LLM scoring works"""
import os
import sys
from dotenv import load_dotenv
from services.llm import score_candidate

# Fix encoding for Windows
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8')

load_dotenv()

# Test data
test_answers = """Вопрос: Опишите конкретный AI/ML проект, над которым вы работали. Какую задачу решали и какой результат получили?
Ответ: Я разработал систему рекомендаций на основе машинного обучения для e-commerce платформы. Использовал collaborative filtering и deep learning. Результат: увеличение конверсии на 15%.

Вопрос: Приведите пример сложного промпта, который вы создавали для LLM (GPT/Claude и т.д.). Что было сложного и как вы это решили?
Ответ: Создавал промпт для генерации технической документации. Проблема была в том, что модель пропускала важные детали. Решил через few-shot examples и chain-of-thought prompting.

Вопрос: Опишите ситуацию, когда AI модель дала неверный результат. Как вы это обнаружили и что сделали?
Ответ: Модель классификации давала ложные срабатывания. Обнаружил через анализ confusion matrix. Исправил через балансировку данных и добавление новых признаков."""

print("Testing LLM scoring...")
print("=" * 50)

try:
    result = score_candidate(test_answers)
    
    if result.get("has_error"):
        print("ERROR:")
        print(result.get("summary", "Unknown error"))
        if result.get("error"):
            print(f"\nError details: {result.get('error')[:200]}")
    else:
        print("SUCCESS!")
        print(f"\nProvider: {result.get('provider', 'unknown')}")
        print(f"\nScores:")
        print(f"  AI Thinking: {result.get('ai_thinking', 0)}/10")
        print(f"  Practical Experience: {result.get('practical_experience', 0)}/10")
        print(f"  Communication: {result.get('communication', 0)}/10")
        print(f"  Total: {result.get('total', 0)}/10")
        print(f"  Hot Candidate: {result.get('hot_candidate', False)}")
        print(f"\nSummary: {result.get('summary', '')}")
        
except Exception as e:
    print(f"EXCEPTION: {e}")
    import traceback
    traceback.print_exc()
