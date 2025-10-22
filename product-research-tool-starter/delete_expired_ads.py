"""
Delete ads with expired image URLs (older than X days)
Facebook's signed URLs expire after 24-72 hours
"""

import os
from datetime import datetime, timedelta
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    print("❌ DATABASE_URL not found in .env file")
    exit(1)

engine = create_engine(DATABASE_URL)

print("🔒 DELETE ADS WITH EXPIRED IMAGE URLS")
print("=" * 80)
print("Facebook's signed image URLs expire after 24-72 hours")
print("This script removes ads where the image URLs are likely expired")
print("=" * 80)

with engine.connect() as conn:
    # Show total ads
    result = conn.execute(text("SELECT COUNT(*) FROM adcreative"))
    total_count = result.scalar()
    print(f"\n📊 Total ads in database: {total_count}")
    
    # Show ads older than 3 days
    result = conn.execute(text("""
        SELECT COUNT(*) 
        FROM adcreative 
        WHERE first_seen_ts < NOW() - INTERVAL '3 days'
    """))
    older_3_days = result.scalar()
    print(f"🕒 Ads older than 3 days (URLs likely expired): {older_3_days}")
    
    # Show ads older than 2 days
    result = conn.execute(text("""
        SELECT COUNT(*) 
        FROM adcreative 
        WHERE first_seen_ts < NOW() - INTERVAL '2 days'
    """))
    older_2_days = result.scalar()
    print(f"🕒 Ads older than 2 days (URLs likely expired): {older_2_days}")
    
    # Show ads older than 1 day
    result = conn.execute(text("""
        SELECT COUNT(*) 
        FROM adcreative 
        WHERE first_seen_ts < NOW() - INTERVAL '1 day'
    """))
    older_1_day = result.scalar()
    print(f"🕒 Ads older than 1 day (URLs might be expired): {older_1_day}")
    
    # Show fresh ads
    result = conn.execute(text("""
        SELECT COUNT(*) 
        FROM adcreative 
        WHERE first_seen_ts >= NOW() - INTERVAL '1 day'
    """))
    fresh_ads = result.scalar()
    print(f"✅ Ads less than 1 day old (URLs still valid): {fresh_ads}")
    
    print("\n" + "=" * 80)
    print("DELETE OPTIONS:")
    print("1. Delete ads older than 3 days (keep last 3 days)")
    print("2. Delete ads older than 2 days (keep last 2 days)")
    print("3. Delete ads older than 1 day (keep last 24 hours only)")
    print("4. Cancel (don't delete anything)")
    print("=" * 80)
    
    choice = input("\nEnter your choice (1-4): ").strip()
    
    if choice == "1":
        delete_query = "DELETE FROM adcreative WHERE first_seen_ts < NOW() - INTERVAL '3 days'"
        delete_count = older_3_days
        keep_days = 3
    elif choice == "2":
        delete_query = "DELETE FROM adcreative WHERE first_seen_ts < NOW() - INTERVAL '2 days'"
        delete_count = older_2_days
        keep_days = 2
    elif choice == "3":
        delete_query = "DELETE FROM adcreative WHERE first_seen_ts < NOW() - INTERVAL '1 day'"
        delete_count = older_1_day
        keep_days = 1
    elif choice == "4":
        print("❌ Cancelled - no ads deleted")
        exit(0)
    else:
        print("❌ Invalid choice")
        exit(1)
    
    # Confirm deletion
    print(f"\n⚠️  WARNING: This will delete {delete_count} ads older than {keep_days} day(s)")
    print(f"📊 {total_count - delete_count} recent ads will be kept (with valid image URLs)")
    confirm = input(f"\nType 'DELETE' to confirm: ")
    
    if confirm != "DELETE":
        print("❌ Deletion cancelled")
        exit(0)
    
    # Delete ads
    print(f"\n🗑️  Deleting ads older than {keep_days} day(s)...")
    conn.execute(text(delete_query))
    conn.commit()
    
    # Verify
    result = conn.execute(text("SELECT COUNT(*) FROM adcreative"))
    remaining = result.scalar()
    deleted = total_count - remaining
    
    print(f"\n✅ Successfully deleted {deleted} ads with expired URLs")
    print(f"📊 Remaining ads in database: {remaining} (with fresh, valid image URLs)")

print("\n" + "=" * 80)
print("✅ Done!")
print("\n💡 TIP: Run this script regularly to keep only ads with valid image URLs")
