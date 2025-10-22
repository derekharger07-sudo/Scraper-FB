"""
Delete ads with missing creatives or favicons
Cleans up incomplete scraping data
"""

import os
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    print("❌ DATABASE_URL not found in .env file")
    exit(1)

engine = create_engine(DATABASE_URL)

print("🧹 DELETE INCOMPLETE ADS")
print("=" * 80)

with engine.connect() as conn:
    # Show total ads
    result = conn.execute(text("SELECT COUNT(*) FROM adcreative"))
    total_count = result.scalar()
    print(f"📊 Total ads in database: {total_count}")
    
    # Show ads with missing creative
    result = conn.execute(text("""
        SELECT COUNT(*) 
        FROM adcreative 
        WHERE video_url IS NULL OR video_url = ''
    """))
    missing_creative = result.scalar()
    print(f"❌ Ads with missing creative (image/video): {missing_creative}")
    
    # Show ads with missing favicon
    result = conn.execute(text("""
        SELECT COUNT(*) 
        FROM adcreative 
        WHERE advertiser_favicon IS NULL OR advertiser_favicon = ''
    """))
    missing_favicon = result.scalar()
    print(f"❌ Ads with missing favicon: {missing_favicon}")
    
    # Show ads with missing both
    result = conn.execute(text("""
        SELECT COUNT(*) 
        FROM adcreative 
        WHERE (video_url IS NULL OR video_url = '') 
        AND (advertiser_favicon IS NULL OR advertiser_favicon = '')
    """))
    missing_both = result.scalar()
    print(f"❌ Ads with missing BOTH: {missing_both}")
    
    # Show ads with missing either
    result = conn.execute(text("""
        SELECT COUNT(*) 
        FROM adcreative 
        WHERE (video_url IS NULL OR video_url = '') 
        OR (advertiser_favicon IS NULL OR advertiser_favicon = '')
    """))
    missing_either = result.scalar()
    print(f"❌ Ads with missing creative OR favicon: {missing_either}")
    
    print("\n" + "=" * 80)
    print("DELETE OPTIONS:")
    print("1. Delete ads with missing creative only")
    print("2. Delete ads with missing favicon only")
    print("3. Delete ads with missing BOTH creative AND favicon")
    print("4. Delete ads with missing creative OR favicon (either one)")
    print("5. Cancel (don't delete anything)")
    print("=" * 80)
    
    choice = input("\nEnter your choice (1-5): ").strip()
    
    if choice == "1":
        delete_query = "DELETE FROM adcreative WHERE video_url IS NULL OR video_url = ''"
        delete_count = missing_creative
        description = "missing creative"
    elif choice == "2":
        delete_query = "DELETE FROM adcreative WHERE advertiser_favicon IS NULL OR advertiser_favicon = ''"
        delete_count = missing_favicon
        description = "missing favicon"
    elif choice == "3":
        delete_query = """DELETE FROM adcreative 
                         WHERE (video_url IS NULL OR video_url = '') 
                         AND (advertiser_favicon IS NULL OR advertiser_favicon = '')"""
        delete_count = missing_both
        description = "missing BOTH creative and favicon"
    elif choice == "4":
        delete_query = """DELETE FROM adcreative 
                         WHERE (video_url IS NULL OR video_url = '') 
                         OR (advertiser_favicon IS NULL OR advertiser_favicon = '')"""
        delete_count = missing_either
        description = "missing creative OR favicon"
    elif choice == "5":
        print("❌ Cancelled - no ads deleted")
        exit(0)
    else:
        print("❌ Invalid choice")
        exit(1)
    
    # Confirm deletion
    print(f"\n⚠️  WARNING: This will delete {delete_count} ads with {description}")
    print(f"📊 {total_count - delete_count} complete ads will be kept")
    confirm = input(f"\nType 'DELETE' to confirm: ")
    
    if confirm != "DELETE":
        print("❌ Deletion cancelled")
        exit(0)
    
    # Delete ads
    print(f"\n🗑️  Deleting ads with {description}...")
    conn.execute(text(delete_query))
    conn.commit()
    
    # Verify
    result = conn.execute(text("SELECT COUNT(*) FROM adcreative"))
    remaining = result.scalar()
    deleted = total_count - remaining
    
    print(f"\n✅ Successfully deleted {deleted} ads")
    print(f"📊 Remaining ads in database: {remaining}")

print("\n" + "=" * 80)
print("✅ Done!")
