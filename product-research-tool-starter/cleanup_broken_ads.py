"""
Clean up broken and spam ads from database
- Login pages, error pages, no creatives
- Romance/fantasy novel spam ads (Dreame, Worth Reading, etc.)
"""

import os
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

# Load .env file
load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    print("❌ DATABASE_URL not found in .env file")
    exit(1)

# Connect to database
engine = create_engine(DATABASE_URL)

print("🔍 Finding broken and spam ads...")

with engine.connect() as conn:
    # Count broken ads (login pages, errors, no creative)
    result = conn.execute(text("""
        SELECT COUNT(*) 
        FROM ad_creatives 
        WHERE product_name LIKE '%Login%' 
           OR product_name LIKE '%login%'
           OR product_name LIKE '%Sign in%'
           OR product_name LIKE '%Error%'
           OR product_name LIKE '%404%'
           OR (video_url IS NULL AND image_url IS NULL)
    """))
    broken_count = result.scalar()
    print(f"📊 Broken ads (login/error/no creative): {broken_count}")
    
    # Count spam ads (romance/fantasy novels)
    result = conn.execute(text("""
        SELECT COUNT(*) 
        FROM ad_creatives 
        WHERE advertiser_name ILIKE '%dreame%'
           OR advertiser_name ILIKE '%worth reading%'
           OR advertiser_name ILIKE '%novels lover%'
           OR advertiser_name ILIKE '%romance stories%'
           OR advertiser_name ILIKE '%happyday%'
           OR advertiser_name ILIKE '%myno%'
           OR advertiser_name ILIKE '%webnovel%'
           OR advertiser_name ILIKE '%goodnovel%'
           OR product_name ILIKE '%alpha%'
           OR product_name ILIKE '%luna%'
           OR product_name ILIKE '%werewolf%'
           OR product_name ILIKE '%breed me%'
           OR product_name ILIKE '%daddy alpha%'
           OR product_name ILIKE '%betrayal%'
           OR product_name ILIKE '%revenge%'
           OR product_name ILIKE '%stepmother%'
           OR product_name ILIKE '%stepdad%'
           OR product_name ILIKE '%stepson%'
           OR product_name ILIKE '%fighter%'
           OR product_name ILIKE '%survivor%'
           OR product_name ILIKE '%vampire%'
           OR product_name ILIKE '%billionaire%'
           OR product_name ILIKE '%ceo romance%'
           OR product_name ILIKE '%bodyguard%'
           OR product_name ILIKE '%rejected%'
           OR product_name ILIKE '%romance novel%'
           OR product_name ILIKE '%chapter%'
           OR product_name ILIKE '%book one%'
           OR product_name ILIKE '%episode%'
           OR landing_url LIKE '%dreame.com%'
           OR landing_url LIKE '%goodnovel.com%'
           OR landing_url LIKE '%webnovel.com%'
           OR landing_url LIKE '%ficfun.com%'
           OR landing_url LIKE '%bravonovel.com%'
           OR landing_url LIKE '%play.google.com%'
           OR landing_url LIKE '%apps.apple.com%'
           OR landing_url LIKE '%app.google.com%'
    """))
    spam_count = result.scalar()
    print(f"📊 Spam ads (romance/fantasy novels): {spam_count}")
    
    total_count = broken_count + spam_count
    
    if total_count == 0:
        print("✅ No broken or spam ads to clean up!")
        exit(0)
    
    # Ask for confirmation
    confirm = input(f"\n⚠️  Delete {total_count} total ads ({broken_count} broken + {spam_count} spam)? (yes/no): ")
    
    if confirm.lower() != 'yes':
        print("❌ Cleanup cancelled")
        exit(0)
    
    # Delete broken ads
    if broken_count > 0:
        conn.execute(text("""
            DELETE FROM ad_creatives 
            WHERE product_name LIKE '%Login%' 
               OR product_name LIKE '%login%'
               OR product_name LIKE '%Sign in%'
               OR product_name LIKE '%Error%'
               OR product_name LIKE '%404%'
               OR (video_url IS NULL AND image_url IS NULL)
        """))
        print(f"✅ Deleted {broken_count} broken ads")
    
    # Delete spam ads
    if spam_count > 0:
        conn.execute(text("""
            DELETE FROM ad_creatives 
            WHERE advertiser_name ILIKE '%dreame%'
               OR advertiser_name ILIKE '%worth reading%'
               OR advertiser_name ILIKE '%novels lover%'
               OR advertiser_name ILIKE '%romance stories%'
               OR advertiser_name ILIKE '%happyday%'
               OR advertiser_name ILIKE '%myno%'
               OR advertiser_name ILIKE '%webnovel%'
               OR advertiser_name ILIKE '%goodnovel%'
               OR product_name ILIKE '%alpha%'
               OR product_name ILIKE '%luna%'
               OR product_name ILIKE '%werewolf%'
               OR product_name ILIKE '%breed me%'
               OR product_name ILIKE '%daddy alpha%'
               OR product_name ILIKE '%betrayal%'
               OR product_name ILIKE '%revenge%'
               OR product_name ILIKE '%stepmother%'
               OR product_name ILIKE '%stepdad%'
               OR product_name ILIKE '%stepson%'
               OR product_name ILIKE '%fighter%'
               OR product_name ILIKE '%survivor%'
               OR product_name ILIKE '%vampire%'
               OR product_name ILIKE '%billionaire%'
               OR product_name ILIKE '%ceo romance%'
               OR product_name ILIKE '%bodyguard%'
               OR product_name ILIKE '%rejected%'
               OR product_name ILIKE '%romance novel%'
               OR product_name ILIKE '%chapter%'
               OR product_name ILIKE '%book one%'
               OR product_name ILIKE '%episode%'
               OR landing_url LIKE '%dreame.com%'
               OR landing_url LIKE '%goodnovel.com%'
               OR landing_url LIKE '%webnovel.com%'
               OR landing_url LIKE '%ficfun.com%'
               OR landing_url LIKE '%bravonovel.com%'
               OR landing_url LIKE '%play.google.com%'
               OR landing_url LIKE '%apps.apple.com%'
               OR landing_url LIKE '%app.google.com%'
        """))
        print(f"✅ Deleted {spam_count} spam ads")
    
    conn.commit()
    
    # Count remaining ads
    result = conn.execute(text("SELECT COUNT(*) FROM ad_creatives"))
    remaining = result.scalar()
    
    print(f"\n📊 Remaining ads: {remaining}")
    print("🎉 Database cleaned up successfully!")
