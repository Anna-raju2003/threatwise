"""
app/extensions.py
-----------------
Creates Flask extension objects in one place so they can be imported cleanly
by app/__init__.py and by route/service files without circular import issues.
"""

from flask_bcrypt import Bcrypt
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

# Password hashing helper
bcrypt = Bcrypt()

# Cross-Origin Resource Sharing helper (allows React frontend to call Flask API)
cors = CORS()

# JSON Web Token authentication helper
jwt = JWTManager()

# Basic rate limiter (protects login/register/detector routes from abuse)
limiter = Limiter(
    key_func=get_remote_address,
    default_limits=[],  # Apply explicit limits only on sensitive endpoints
)
