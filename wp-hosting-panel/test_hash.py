from passlib.context import CryptContext

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

password = "admin123"
hashed = pwd_context.hash(password)
print("Hash:", hashed)
print("Hash length:", len(hashed))

verify = pwd_context.verify(password, hashed)
print("Verify:", verify)
