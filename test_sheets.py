"""
Test script for Google Sheets integration
"""
import os
from dotenv import load_dotenv
from services.sheets import append_candidate_row

# Load environment variables
load_dotenv()


def test_append_row():
    """Test appending a candidate row to Google Sheets"""
    try:
        # Test payload
        test_payload = {
            'tg_user_id': '123456789',
            'tg_username': 'test_user',
            'answers': 'Test answers to screening questions',
            'link': 'https://github.com/testuser/ai-project',
            'score_total': '8.5',
            'score_ai': '9',
            'score_practical': '8',
            'score_comm': '8.5',
            'explanation': 'Strong candidate with good AI experience',
            'hot': 'Yes'
        }
        
        # Append row
        append_candidate_row(test_payload)
        print("OK")
        
    except FileNotFoundError as e:
        print(f"Error: {e}")
        print("Make sure credentials.json exists in the project root.")
    except ValueError as e:
        print(f"Error: {e}")
        print("Make sure SHEET_ID is set in your .env file.")
    except Exception as e:
        print(f"Error: {e}")


if __name__ == "__main__":
    test_append_row()
