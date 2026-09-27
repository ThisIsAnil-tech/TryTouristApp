import asyncio
import os
import sys
from motor.motor_asyncio import AsyncIOMotorClient
import uuid
from datetime import datetime

# Hack to import from app
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))
from app.core.config import settings
from app.core.security import get_password_hash
from app.models.user import UserInDB

async def seed_admin():
    print("Connecting to MongoDB...")
    client = AsyncIOMotorClient(settings.MONGODB_URI)
    db = client[settings.MONGODB_DB_NAME]
    
    admin_email = settings.ADMIN_EMAILS_OR_BOOTSTRAP_SECRET.split(",")[0].strip().lower()
    if not admin_email:
        print("No admin email configured in environment. Skipping.")
        return

    existing_admin = await db.users.find_one({"email_normalized": admin_email})
    if existing_admin:
        print(f"Admin account for {admin_email} already exists.")
        return

    # Use a generic secure default password or logic to generate one, 
    # but the prompt strictly says: never hardcode a password.
    # We expect the admin to log in with this environment-provided email
    # and a password they might have set or we generate a secure one and print it once.
    import secrets
    import string
    alphabet = string.ascii_letters + string.digits + string.punctuation
    generated_password = ''.join(secrets.choice(alphabet) for i in range(16))
    
    user_id = str(uuid.uuid4())
    admin_user = UserInDB(
        _id=user_id,
        email_normalized=admin_email,
        password_hash=get_password_hash(generated_password),
        full_name="System Administrator",
        role="admin",
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow()
    )
    
    await db.users.insert_one(admin_user.model_dump(by_alias=True))
    print("="*50)
    print("ADMIN ACCOUNT SEEDED SUCCESSFULLY")
    print(f"Email: {admin_email}")
    print(f"Password: {generated_password}")
    print("PLEASE SAVE THIS PASSWORD NOW. IT WILL NOT BE SHOWN AGAIN.")
    print("="*50)
    
    client.close()

if __name__ == "__main__":
    asyncio.run(seed_admin())
