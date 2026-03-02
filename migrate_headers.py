"""One-time migration script to fix Google Sheets headers"""
import asyncio
from services.sheets import migrate_headers

if __name__ == "__main__":
    print("Migrating Google Sheets headers...")
    try:
        migrate_headers()
        print("✅ Headers migrated successfully!")
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
