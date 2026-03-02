"""Test script to verify LLM scoring and JSON parsing works correctly"""
import os
import sys
from dotenv import load_dotenv
from services.llm import score_candidate

# Fix encoding for Windows
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8')

load_dotenv()

# Sample candidate answers for testing
sample_answers = """Вопрос: Какой у вас опыт работы с AI/ML?
Ответ: Работаю с машинным обучением уже 3 года. Разрабатывал модели для компьютерного зрения и NLP. Использовал TensorFlow, PyTorch, scikit-learn.

Вопрос: Опишите ваш самый интересный AI проект.
Ответ: Создал систему распознавания эмоций по голосу для call-центра. Использовал LSTM и достиг точности 87%. Проект внедрен в продакшн.

Вопрос: Как вы подходите к решению сложных технических задач?
Ответ: Сначала анализирую проблему, разбиваю на подзадачи, ищу аналогичные решения, прототипирую быстрое решение, затем оптимизирую.

Вопрос: Пришлите ссылку на ваш AI проект (GitHub/demo/video/post).
Ответ: https://github.com/user/emotion-detection

Вопрос: Как вы следите за новостями в области AI?
Ответ: Читаю ArXiv, подписан на несколько AI-блогов, участвую в конференциях, экспериментирую с новыми моделями.

Вопрос: Что для вас важно в работе?
Ответ: Интересные задачи, возможность учиться, работа в команде профессионалов, видеть результат своей работы."""

if __name__ == "__main__":
    print("Testing LLM scoring and JSON parsing...")
    print("=" * 60)
    
    # Check if API keys are set
    gemini_key = os.getenv("GEMINI_API_KEY")
    openai_key = os.getenv("OPENAI_API_KEY")
    openrouter_key = os.getenv("OPENROUTER_API_KEY")
    
    print(f"GEMINI_API_KEY: {'Set' if gemini_key else 'Not set'}")
    print(f"OPENAI_API_KEY: {'Set' if openai_key else 'Not set'}")
    print(f"OPENROUTER_API_KEY: {'Set' if openrouter_key else 'Not set'}")
    print(f"GEMINI_MODEL: {os.getenv('GEMINI_MODEL', 'gemini-1.5-flash')}")
    print(f"OPENROUTER_MODEL: {os.getenv('OPENROUTER_MODEL', 'meta-llama/llama-3.1-8b-instruct:free')}")
    print(f"LLM_PROVIDER: {os.getenv('LLM_PROVIDER', 'auto-detect')}")
    print()
    
    try:
        result = score_candidate(sample_answers)
        
        print("✅ SUCCESS!")
        provider = result.get('provider', 'unknown')
        print(f"\nProvider used: {provider}")
        
        if provider == "unknown":
            print("⚠️  WARNING: Provider is unknown - check if scoring actually worked")
        print(f"\nScores (must be numbers, not strings):")
        
        # Check that scores are numbers
        ai_thinking = result.get('ai_thinking', 0)
        practical_experience = result.get('practical_experience', 0)
        communication = result.get('communication', 0)
        total = result.get('total', 0)
        hot_candidate = result.get('hot_candidate', False)
        
        print(f"  ai_thinking: {ai_thinking} (type: {type(ai_thinking).__name__})")
        print(f"  practical_experience: {practical_experience} (type: {type(practical_experience).__name__})")
        print(f"  communication: {communication} (type: {type(communication).__name__})")
        print(f"  total: {total} (type: {type(total).__name__})")
        print(f"  hot_candidate: {hot_candidate} (type: {type(hot_candidate).__name__})")
        
        # Verify all required keys exist
        required_keys = ['ai_thinking', 'practical_experience', 'communication', 
                        'total', 'hot_candidate', 'explanations', 'summary']
        missing_keys = [key for key in required_keys if key not in result]
        
        if missing_keys:
            print(f"\n⚠️  WARNING: Missing keys: {missing_keys}")
        else:
            print(f"\n✅ All required keys present")
        
        # Check explanations
        explanations = result.get('explanations', {})
        if isinstance(explanations, dict):
            print(f"\nExplanations:")
            for key in ['ai_thinking', 'practical_experience', 'communication']:
                if key in explanations:
                    print(f"  {key}: {explanations[key][:80]}...")
        else:
            print(f"\n⚠️  WARNING: explanations is not a dict: {type(explanations)}")
        
        print(f"\nSummary: {result.get('summary', '')[:100]}...")
        
        if result.get('has_error'):
            print(f"\n⚠️  WARNING: Has error flag set")
            print(f"Error: {result.get('error', 'Unknown')}")
        
        print("\n" + "=" * 60)
        print("✅ Test completed successfully!")
        
    except Exception as e:
        print(f"\n❌ EXCEPTION: {e}")
        import traceback
        traceback.print_exc()
