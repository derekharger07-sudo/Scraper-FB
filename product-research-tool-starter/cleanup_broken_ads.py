"""
Clean up broken ads from database (login pages, error pages, no creatives)
Run this on your local PC to remove the "Login • Instagram" ads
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

print("🔍 Finding broken ads...")

with engine.connect() as conn:
    # Count broken ads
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
    print(f"📊 Found {broken_count} broken ads")
    
    if broken_count == 0:
        print("✅ No broken ads to clean up!")
        exit(0)
    
    # Ask for confirmation
    confirm = input(f"\n⚠️  Delete {broken_count} broken ads? (yes/no): ")
    
    if confirm.lower() != 'yes':
        print("❌ Cleanup cancelled")
        exit(0)
    
    # Delete broken ads
    conn.execute(text("""
        DELETE FROM ad_creatives 
        WHERE product_name LIKE '%Login%' 
           OR product_name LIKE '%login%'
           OR product_name LIKE '%Sign in%'
           OR product_name LIKE '%Error%'
           OR product_name LIKE '%404%'
           OR (video_url IS NULL AND image_url IS NULL)
    """))
    
    conn.commit()
    
    # Count remaining ads
    result = conn.execute(text("SELECT COUNT(*) FROM ad_creatives"))
    remaining = result.scalar()
    
    print(f"✅ Deleted {broken_count} broken ads")
    print(f"📊 Remaining ads: {remaining}")
    print("\n🎉 Database cleaned up successfully!")
