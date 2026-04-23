import os
import sys
from datetime import datetime, timedelta
import jwt

SECRET_KEY = "ae2692b23335effd473dd17c3d38656f1e959b5a8feee53ad3a339a1fad7b598e"

def create_token(email: str, user_id: str = "test-user"):
    payload = {
        "sub": user_id,
        "email": email,
        "exp": datetime.utcnow() + timedelta(days=7)
    }
    token = jwt.encode(payload, SECRET_KEY, algorithm="HS256")
    return token

if __name__ == "__main__":
    email = sys.argv[1] if len(sys.argv) > 1 else "test@example.com"
    token = create_token(email)
    print(f"Token for {email}:")
    print(token)