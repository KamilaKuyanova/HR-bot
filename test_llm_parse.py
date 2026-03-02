"""Test script to verify JSON extraction from markdown fences"""
import sys
from services.llm import extract_json

# Fix encoding for Windows
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8')

# Test case 1: JSON wrapped in ```json ... ```
test_case_1 = """```json
{
  "ai_thinking": 8,
  "practical_experience": 7,
  "communication": 9,
  "total": 8.0,
  "hot_candidate": true,
  "explanations": {
    "ai_thinking": "Кандидат демонстрирует хорошее понимание AI концепций",
    "practical_experience": "Есть практический опыт работы с ML моделями",
    "communication": "Отличные коммуникативные навыки"
  },
  "summary": "Сильный кандидат с хорошим опытом"
}
```"""

# Test case 2: JSON wrapped in ``` ... ```
test_case_2 = """```
{
  "ai_thinking": 5,
  "practical_experience": 4,
  "communication": 6,
  "total": 5.0,
  "hot_candidate": false,
  "explanations": {
    "ai_thinking": "Базовое понимание",
    "practical_experience": "Ограниченный опыт",
    "communication": "Средний уровень"
  },
  "summary": "Средний кандидат"
}
```"""

# Test case 3: JSON without markdown
test_case_3 = """{
  "ai_thinking": 9,
  "practical_experience": 8,
  "communication": 9,
  "total": 8.7,
  "hot_candidate": true,
  "explanations": {
    "ai_thinking": "Отличное понимание",
    "practical_experience": "Много опыта",
    "communication": "Превосходно"
  },
  "summary": "Отличный кандидат"
}"""

# Test case 4: Invalid JSON (should return fallback)
test_case_4 = """Some random text without JSON"""

if __name__ == "__main__":
    print("Testing JSON extraction from markdown fences...")
    print("=" * 60)
    
    test_cases = [
        ("JSON in ```json ... ```", test_case_1),
        ("JSON in ``` ... ```", test_case_2),
        ("JSON without markdown", test_case_3),
        ("Invalid text (should return fallback)", test_case_4)
    ]
    
    for i, (description, test_text) in enumerate(test_cases, 1):
        print(f"\nTest {i}: {description}")
        print("-" * 60)
        print(f"Input (first 100 chars): {test_text[:100]}...")
        print()
        
        try:
            result = extract_json(test_text)
            
            print("✅ SUCCESS!")
            print(f"Parsed dict:")
            print(f"  ai_thinking: {result.get('ai_thinking', 'N/A')}")
            print(f"  practical_experience: {result.get('practical_experience', 'N/A')}")
            print(f"  communication: {result.get('communication', 'N/A')}")
            print(f"  total: {result.get('total', 'N/A')}")
            print(f"  hot_candidate: {result.get('hot_candidate', 'N/A')}")
            print(f"  summary: {result.get('summary', 'N/A')[:50]}...")
            
            if result.get('raw_response'):
                print(f"  raw_response (first 100 chars): {result.get('raw_response', '')[:100]}...")
                
        except Exception as e:
            print(f"❌ EXCEPTION: {e}")
            import traceback
            traceback.print_exc()
    
    print("\n" + "=" * 60)
    print("✅ All tests completed!")
