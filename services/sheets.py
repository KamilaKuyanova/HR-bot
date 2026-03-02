"""
Google Sheets service for storing candidate responses using gspread
"""
import os
from datetime import datetime, timezone
from dotenv import load_dotenv
import gspread
from google.oauth2 import service_account

# Load environment variables
load_dotenv()

# Google Sheets API scope
SCOPES = ['https://www.googleapis.com/auth/spreadsheets']
SERVICE_ACCOUNT_FILE = 'credentials.json'

# Header row for the spreadsheet - exact column order
HEADER = [
    'ts_utc',
    'tg_user_id',
    'tg_username',
    'answers',
    'link',
    'score_total',
    'score_ai_thinking',
    'score_practical_experience',
    'score_communication',
    'hot_candidate',
    'explanation',
    'raw_response'
]


def _get_client():
    """
    Get gspread client using service account credentials
    
    Returns:
        gspread.Client instance
    """
    if not os.path.exists(SERVICE_ACCOUNT_FILE):
        raise FileNotFoundError(
            f"Credentials file '{SERVICE_ACCOUNT_FILE}' not found. "
            "Please place your Google service account JSON file in the project root."
        )
    
    creds = service_account.Credentials.from_service_account_file(
        SERVICE_ACCOUNT_FILE,
        scopes=SCOPES
    )
    client = gspread.authorize(creds)
    return client


def _get_worksheet():
    """
    Get the first worksheet from the spreadsheet
    
    Returns:
        gspread.Worksheet instance
    """
    sheet_id = os.getenv("SHEET_ID")
    if not sheet_id:
        raise ValueError("SHEET_ID not found in environment variables. Please check your .env file.")
    
    client = _get_client()
    spreadsheet = client.open_by_key(sheet_id)
    worksheet = spreadsheet.sheet1  # Get first worksheet
    return worksheet


def ensure_header(worksheet) -> None:
    """
    Ensure header row exists and matches HEADER constant.
    If first row doesn't match or is missing, overwrite it with HEADER.
    
    Args:
        worksheet: gspread.Worksheet instance
    """
    try:
        # Read first row values
        first_row = worksheet.row_values(1)
        
        # Check if header matches (exact match)
        header_matches = (
            len(first_row) >= len(HEADER) and
            first_row[:len(HEADER)] == HEADER
        )
        
        # If doesn't match or is missing/short, overwrite first row
        if not header_matches or len(first_row) < len(HEADER):
            # Overwrite first row with HEADER (A1:L1 for 12 columns)
            # L is the 12th column (A=1, B=2, ..., L=12)
            last_col_letter = chr(64 + len(HEADER))  # L for 12 columns
            range_name = f'A1:{last_col_letter}1'
            worksheet.update(range_name, [HEADER], value_input_option='RAW')
    except Exception as e:
        # If row doesn't exist or other error, try to update
        try:
            # Try updating with full header row
            last_col_letter = chr(64 + len(HEADER))
            range_name = f'A1:{last_col_letter}1'
            worksheet.update(range_name, [HEADER], value_input_option='RAW')
        except Exception:
            # If that fails, try updating cell by cell
            try:
                for i, header_value in enumerate(HEADER):
                    col_letter = chr(65 + i)  # A=65, B=66, etc.
                    cell_name = f'{col_letter}1'
                    worksheet.update(cell_name, [[header_value]], value_input_option='RAW')
            except Exception:
                pass


def append_candidate_row(payload: dict) -> None:
    """
    Append candidate data row to Google Sheet
    
    Behavior:
    - Opens spreadsheet by SHEET_ID, uses first worksheet
    - Ensures header row exists and matches HEADER
    - Appends one row per candidate (RAW format)
    
    Args:
        payload: Dictionary with candidate data
            Expected keys:
            - tg_user_id: Telegram user ID
            - tg_username: Telegram username
            - answers: Answers to questions (string or JSON string)
            - link: Link to AI work (optional)
            - score_total: Total score (optional)
            - score_ai_thinking: AI thinking score (optional)
            - score_practical_experience: Practical experience score (optional)
            - score_communication: Communication score (optional)
            - hot_candidate: Hot flag (TRUE/FALSE string)
            - explanation: Explanation/analysis (optional, concise)
            - raw_response: Raw LLM response (optional)
    
    Raises:
        FileNotFoundError: If credentials.json is not found
        ValueError: If SHEET_ID is not in environment variables
        Exception: For other errors during sheet operations
    """
    worksheet = _get_worksheet()
    
    # Ensure header exists before appending
    ensure_header(worksheet)
    
    # Prepare row data according to header order
    ts_utc = datetime.now(timezone.utc).isoformat()
    
    # Convert hot_candidate to TRUE/FALSE string
    hot_value = payload.get('hot_candidate', '')
    if isinstance(hot_value, bool):
        hot_value = 'TRUE' if hot_value else 'FALSE'
    elif isinstance(hot_value, str):
        # Convert Yes/No/True/False to TRUE/FALSE
        if hot_value.upper() in ['YES', 'TRUE', '1']:
            hot_value = 'TRUE'
        elif hot_value.upper() in ['NO', 'FALSE', '0', '']:
            hot_value = 'FALSE'
        else:
            hot_value = 'FALSE'
    else:
        hot_value = 'FALSE'
    
    # Get explanation - make it concise (3-6 lines max)
    explanation = payload.get('explanation', '')
    if explanation:
        # Limit to reasonable length (approximately 3-6 lines)
        lines = explanation.split('\n')
        if len(lines) > 6:
            explanation = '\n'.join(lines[:6]) + '...'
        # Remove any Python exception traces
        if 'Traceback' in explanation or 'File "' in explanation:
            explanation = explanation.split('Traceback')[0].strip()
    
    # Prepare row data according to header order
    row_data = [
        payload.get('ts_utc', ts_utc),
        payload.get('tg_user_id', ''),
        payload.get('tg_username', ''),
        payload.get('answers', ''),
        payload.get('link', ''),
        payload.get('score_total', ''),
        payload.get('score_ai_thinking', ''),
        payload.get('score_practical_experience', ''),
        payload.get('score_communication', ''),
        hot_value,
        explanation,
        payload.get('raw_response', '')
    ]
    
    # Append row in RAW format
    worksheet.append_row(row_data, value_input_option='RAW')


def get_all_records() -> list:
    """
    Get all records from the spreadsheet
    
    Returns:
        List of dictionaries with record data
    """
    worksheet = _get_worksheet()
    all_values = worksheet.get_all_values()
    
    if not all_values or len(all_values) <= 1:
        return []
    
    # First row is headers
    headers = all_values[0]
    records = []
    
    # Process data rows
    for row in all_values[1:]:
        record = {}
        for i, header in enumerate(headers):
            record[header] = row[i] if i < len(row) else ''
        records.append(record)
    
    return records


def get_all_candidates() -> list[dict]:
    """
    Get all candidate records from the spreadsheet
    
    Returns:
        List of dictionaries with candidate data (same as get_all_records)
    """
    return get_all_records()


def migrate_headers() -> None:
    """
    One-time migration helper: overwrites row 1 with HEADER.
    Use this to fix existing sheets that have wrong headers.
    """
    worksheet = _get_worksheet()
    ensure_header(worksheet)
