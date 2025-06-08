"""
Security and Authentication for PhotoRobot.

This module provides comprehensive security features:
- User authentication and authorization
- API key management
- Encrypted communications
- Audit logging and access control
- Session management
- Security monitoring
"""

import asyncio
import hashlib
import hmac
import logging
import secrets
import time
import uuid
from typing import Dict, Any, List, Optional, Tuple, Set
from pathlib import Path
from dataclasses import dataclass, field
from enum import Enum
import json
import base64

try:
    from cryptography.fernet import Fernet
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa, padding
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    HAS_CRYPTOGRAPHY = True
except ImportError:
    HAS_CRYPTOGRAPHY = False

try:
    import jwt
    HAS_JWT = True
except ImportError:
    HAS_JWT = False

try:
    import bcrypt
    HAS_BCRYPT = True
except ImportError:
    HAS_BCRYPT = False

from ..utils.exceptions import RedByteAiError

logger = logging.getLogger(__name__)

class UserRole(Enum):
    """User roles for access control."""
    ADMIN = "admin"
    OPERATOR = "operator"
    VIEWER = "viewer"
    API_CLIENT = "api_client"

class PermissionLevel(Enum):
    """Permission levels for operations."""
    READ = "read"
    WRITE = "write"
    EXECUTE = "execute"
    ADMIN = "admin"

class AuthenticationMethod(Enum):
    """Authentication methods."""
    PASSWORD = "password"
    API_KEY = "api_key"
    JWT_TOKEN = "jwt_token"
    CERTIFICATE = "certificate"

@dataclass
class User:
    """User account information."""
    user_id: str
    username: str
    email: str
    role: UserRole
    permissions: Set[str] = field(default_factory=set)
    created_at: float = field(default_factory=time.time)
    last_login: Optional[float] = None
    is_active: bool = True
    password_hash: Optional[str] = None
    api_keys: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass
class ApiKey:
    """API key information."""
    key_id: str
    key_hash: str
    user_id: str
    name: str
    permissions: Set[str] = field(default_factory=set)
    created_at: float = field(default_factory=time.time)
    expires_at: Optional[float] = None
    last_used: Optional[float] = None
    is_active: bool = True
    rate_limit: Optional[int] = None
    allowed_ips: List[str] = field(default_factory=list)

@dataclass
class Session:
    """User session information."""
    session_id: str
    user_id: str
    created_at: float = field(default_factory=time.time)
    last_activity: float = field(default_factory=time.time)
    expires_at: float = field(default_factory=lambda: time.time() + 3600)  # 1 hour
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    is_active: bool = True

@dataclass
class AuditEvent:
    """Security audit event."""
    event_id: str
    user_id: Optional[str]
    event_type: str
    description: str
    timestamp: float = field(default_factory=time.time)
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    success: bool = True
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass
class SecurityPolicy:
    """Security policy configuration."""
    password_min_length: int = 8
    password_require_upper: bool = True
    password_require_lower: bool = True
    password_require_digit: bool = True
    password_require_special: bool = True
    session_timeout_minutes: int = 60
    max_failed_logins: int = 5
    lockout_duration_minutes: int = 30
    api_key_expiry_days: int = 365
    jwt_expiry_hours: int = 24
    require_https: bool = True
    audit_retention_days: int = 90

class PasswordManager:
    """Password hashing and verification."""
    
    def __init__(self):
        """Initialize password manager."""
        self.logger = logging.getLogger(f"{__name__}.PasswordManager")
        
        if not HAS_BCRYPT:
            self.logger.warning("bcrypt not available - using fallback hashing")
    
    def hash_password(self, password: str) -> str:
        """Hash password securely."""
        if HAS_BCRYPT:
            salt = bcrypt.gensalt()
            return bcrypt.hashpw(password.encode('utf-8'), salt).decode('utf-8')
        else:
            # Fallback using hashlib (less secure)
            salt = secrets.token_hex(16)
            hash_obj = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), 
                                         salt.encode('utf-8'), 100000)
            return f"pbkdf2${salt}${hash_obj.hex()}"
    
    def verify_password(self, password: str, hash_string: str) -> bool:
        """Verify password against hash."""
        try:
            if HAS_BCRYPT and not hash_string.startswith('pbkdf2$'):
                return bcrypt.checkpw(password.encode('utf-8'), hash_string.encode('utf-8'))
            else:
                # Fallback verification
                parts = hash_string.split('$')
                if len(parts) != 3 or parts[0] != 'pbkdf2':
                    return False
                
                salt, stored_hash = parts[1], parts[2]
                hash_obj = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'),
                                             salt.encode('utf-8'), 100000)
                return hash_obj.hex() == stored_hash
        except Exception as e:
            self.logger.error(f"Password verification failed: {e}")
            return False
    
    def validate_password_strength(self, password: str, policy: SecurityPolicy) -> Tuple[bool, List[str]]:
        """Validate password against security policy."""
        errors = []
        
        if len(password) < policy.password_min_length:
            errors.append(f"Password must be at least {policy.password_min_length} characters")
        
        if policy.password_require_upper and not any(c.isupper() for c in password):
            errors.append("Password must contain at least one uppercase letter")
        
        if policy.password_require_lower and not any(c.islower() for c in password):
            errors.append("Password must contain at least one lowercase letter")
        
        if policy.password_require_digit and not any(c.isdigit() for c in password):
            errors.append("Password must contain at least one digit")
        
        if policy.password_require_special and not any(c in "!@#$%^&*()_+-=[]{}|;:,.<>?" for c in password):
            errors.append("Password must contain at least one special character")
        
        return len(errors) == 0, errors

class CryptoManager:
    """Cryptographic operations manager."""
    
    def __init__(self, master_key: Optional[str] = None):
        """Initialize crypto manager."""
        self.logger = logging.getLogger(f"{__name__}.CryptoManager")
        
        if not HAS_CRYPTOGRAPHY:
            raise RedByteAiError("cryptography library required for security features")
        
        # Initialize encryption key
        if master_key:
            self.master_key = master_key.encode('utf-8')
        else:
            self.master_key = Fernet.generate_key()
        
        self.fernet = Fernet(self.master_key)
    
    def encrypt(self, data: str) -> str:
        """Encrypt string data."""
        try:
            encrypted = self.fernet.encrypt(data.encode('utf-8'))
            return base64.b64encode(encrypted).decode('utf-8')
        except Exception as e:
            self.logger.error(f"Encryption failed: {e}")
            raise RedByteAiError(f"Encryption failed: {e}")
    
    def decrypt(self, encrypted_data: str) -> str:
        """Decrypt string data."""
        try:
            decoded = base64.b64decode(encrypted_data.encode('utf-8'))
            decrypted = self.fernet.decrypt(decoded)
            return decrypted.decode('utf-8')
        except Exception as e:
            self.logger.error(f"Decryption failed: {e}")
            raise RedByteAiError(f"Decryption failed: {e}")
    
    def generate_key_pair(self) -> Tuple[str, str]:
        """Generate RSA key pair for asymmetric encryption."""
        try:
            private_key = rsa.generate_private_key(
                public_exponent=65537,
                key_size=2048
            )
            
            private_pem = private_key.private_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PrivateFormat.PKCS8,
                encryption_algorithm=serialization.NoEncryption()
            )
            
            public_key = private_key.public_key()
            public_pem = public_key.public_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PublicFormat.SubjectPublicKeyInfo
            )
            
            return private_pem.decode('utf-8'), public_pem.decode('utf-8')
            
        except Exception as e:
            self.logger.error(f"Key pair generation failed: {e}")
            raise RedByteAiError(f"Key pair generation failed: {e}")

class JWTManager:
    """JSON Web Token management."""
    
    def __init__(self, secret_key: str, algorithm: str = "HS256"):
        """Initialize JWT manager."""
        self.logger = logging.getLogger(f"{__name__}.JWTManager")
        
        if not HAS_JWT:
            raise RedByteAiError("PyJWT library required for JWT support")
        
        self.secret_key = secret_key
        self.algorithm = algorithm
    
    def create_token(
        self,
        user_id: str,
        permissions: List[str],
        expires_hours: int = 24
    ) -> str:
        """Create JWT token for user."""
        try:
            payload = {
                'user_id': user_id,
                'permissions': permissions,
                'iat': time.time(),
                'exp': time.time() + (expires_hours * 3600),
                'jti': str(uuid.uuid4())  # Token ID
            }
            
            return jwt.encode(payload, self.secret_key, algorithm=self.algorithm)
            
        except Exception as e:
            self.logger.error(f"Token creation failed: {e}")
            raise RedByteAiError(f"Token creation failed: {e}")
    
    def verify_token(self, token: str) -> Optional[Dict[str, Any]]:
        """Verify and decode JWT token."""
        try:
            payload = jwt.decode(token, self.secret_key, algorithms=[self.algorithm])
            
            # Check if token is expired
            if payload.get('exp', 0) < time.time():
                return None
            
            return payload
            
        except jwt.ExpiredSignatureError:
            self.logger.warning("Token expired")
            return None
        except jwt.InvalidTokenError as e:
            self.logger.warning(f"Invalid token: {e}")
            return None
        except Exception as e:
            self.logger.error(f"Token verification failed: {e}")
            return None

class SecurityManager:
    """
    Main security manager for PhotoRobot.
    
    Handles authentication, authorization, user management,
    and security monitoring.
    """
    
    def __init__(
        self,
        config: Optional[Dict[str, Any]] = None,
        storage_path: Optional[str] = None
    ):
        """Initialize security manager."""
        self.logger = logging.getLogger(f"{__name__}.SecurityManager")
        self.config = config or {}
        
        # Initialize security policy
        self.policy = SecurityPolicy(**self.config.get('policy', {}))
        
        # Initialize crypto components
        master_key = self.config.get('master_key')
        self.crypto = CryptoManager(master_key)
        self.password_manager = PasswordManager()
        
        jwt_secret = self.config.get('jwt_secret', secrets.token_urlsafe(32))
        self.jwt_manager = JWTManager(jwt_secret)
        
        # Storage
        self.storage_path = Path(storage_path) if storage_path else Path("security_data")
        self.storage_path.mkdir(exist_ok=True)
        
        # In-memory stores (in production, use proper database)
        self.users: Dict[str, User] = {}
        self.api_keys: Dict[str, ApiKey] = {}
        self.sessions: Dict[str, Session] = {}
        self.audit_log: List[AuditEvent] = []
        self.failed_logins: Dict[str, List[float]] = {}
        
        # Load existing data
        self._load_data()
    
    def _load_data(self) -> None:
        """Load security data from storage."""
        try:
            # Load users
            users_file = self.storage_path / "users.json"
            if users_file.exists():
                with open(users_file, 'r') as f:
                    users_data = json.load(f)
                    self.users = {
                        uid: User(**data) for uid, data in users_data.items()
                    }
            
            # Load API keys
            keys_file = self.storage_path / "api_keys.json"
            if keys_file.exists():
                with open(keys_file, 'r') as f:
                    keys_data = json.load(f)
                    self.api_keys = {
                        kid: ApiKey(**data) for kid, data in keys_data.items()
                    }
            
            # Create default admin user if none exist
            if not self.users:
                self._create_default_admin()
                
        except Exception as e:
            self.logger.error(f"Failed to load security data: {e}")
            # Create default admin on error
            self._create_default_admin()
    
    def _save_data(self) -> None:
        """Save security data to storage."""
        try:
            # Save users
            users_file = self.storage_path / "users.json"
            with open(users_file, 'w') as f:
                users_data = {
                    uid: {
                        **user.__dict__,
                        'permissions': list(user.permissions),
                        'role': user.role.value
                    } for uid, user in self.users.items()
                }
                json.dump(users_data, f, indent=2)
            
            # Save API keys
            keys_file = self.storage_path / "api_keys.json"
            with open(keys_file, 'w') as f:
                keys_data = {
                    kid: {
                        **key.__dict__,
                        'permissions': list(key.permissions)
                    } for kid, key in self.api_keys.items()
                }
                json.dump(keys_data, f, indent=2)
                
        except Exception as e:
            self.logger.error(f"Failed to save security data: {e}")
    
    def _create_default_admin(self) -> None:
        """Create default admin user."""
        admin_id = str(uuid.uuid4())
        default_password = self.config.get('default_admin_password', 'admin123')
        
        admin_user = User(
            user_id=admin_id,
            username="admin",
            email="admin@photorobot.local",
            role=UserRole.ADMIN,
            permissions={"*"},  # All permissions
            password_hash=self.password_manager.hash_password(default_password)
        )
        
        self.users[admin_id] = admin_user
        self._save_data()
        
        self.logger.warning(f"Created default admin user with password: {default_password}")
        self.logger.warning("Please change the default password immediately!")
    
    async def authenticate_user(
        self,
        username: str,
        password: str,
        ip_address: Optional[str] = None
    ) -> Optional[User]:
        """Authenticate user with username and password."""
        
        # Check if user is locked out
        if self._is_user_locked_out(username):
            self._audit_log("login_attempt", f"Locked out user attempted login: {username}",
                          ip_address=ip_address, success=False)
            return None
        
        # Find user
        user = None
        for u in self.users.values():
            if u.username == username and u.is_active:
                user = u
                break
        
        if not user:
            self._record_failed_login(username)
            self._audit_log("login_attempt", f"Login attempt for non-existent user: {username}",
                          ip_address=ip_address, success=False)
            return None
        
        # Verify password
        if not self.password_manager.verify_password(password, user.password_hash):
            self._record_failed_login(username)
            self._audit_log("login_attempt", f"Failed login for user: {username}",
                          user_id=user.user_id, ip_address=ip_address, success=False)
            return None
        
        # Successful login
        user.last_login = time.time()
        self._clear_failed_logins(username)
        self._audit_log("login_success", f"User logged in: {username}",
                      user_id=user.user_id, ip_address=ip_address)
        
        self._save_data()
        return user
    
    async def authenticate_api_key(
        self,
        api_key: str,
        ip_address: Optional[str] = None
    ) -> Optional[Tuple[User, ApiKey]]:
        """Authenticate using API key."""
        
        # Hash the provided key for comparison
        key_hash = hashlib.sha256(api_key.encode()).hexdigest()
        
        # Find matching API key
        api_key_obj = None
        for key in self.api_keys.values():
            if key.key_hash == key_hash and key.is_active:
                api_key_obj = key
                break
        
        if not api_key_obj:
            self._audit_log("api_auth_attempt", "Invalid API key used",
                          ip_address=ip_address, success=False)
            return None
        
        # Check expiration
        if api_key_obj.expires_at and api_key_obj.expires_at < time.time():
            self._audit_log("api_auth_attempt", "Expired API key used",
                          user_id=api_key_obj.user_id, ip_address=ip_address, success=False)
            return None
        
        # Check IP restrictions
        if api_key_obj.allowed_ips and ip_address not in api_key_obj.allowed_ips:
            self._audit_log("api_auth_attempt", f"API key used from unauthorized IP: {ip_address}",
                          user_id=api_key_obj.user_id, ip_address=ip_address, success=False)
            return None
        
        # Find user
        user = self.users.get(api_key_obj.user_id)
        if not user or not user.is_active:
            self._audit_log("api_auth_attempt", "API key for inactive user",
                          user_id=api_key_obj.user_id, ip_address=ip_address, success=False)
            return None
        
        # Update last used
        api_key_obj.last_used = time.time()
        self._audit_log("api_auth_success", f"API key authentication: {api_key_obj.name}",
                      user_id=user.user_id, ip_address=ip_address)
        
        self._save_data()
        return user, api_key_obj
    
    def create_user(
        self,
        username: str,
        email: str,
        password: str,
        role: UserRole,
        permissions: Optional[Set[str]] = None
    ) -> User:
        """Create new user account."""
        
        # Validate password
        is_valid, errors = self.password_manager.validate_password_strength(password, self.policy)
        if not is_valid:
            raise RedByteAiError(f"Password validation failed: {', '.join(errors)}")
        
        # Check if username already exists
        for user in self.users.values():
            if user.username == username:
                raise RedByteAiError(f"Username already exists: {username}")
        
        user_id = str(uuid.uuid4())
        password_hash = self.password_manager.hash_password(password)
        
        user = User(
            user_id=user_id,
            username=username,
            email=email,
            role=role,
            permissions=permissions or set(),
            password_hash=password_hash
        )
        
        self.users[user_id] = user
        self._save_data()
        
        self._audit_log("user_created", f"User created: {username}", user_id=user_id)
        return user
    
    def create_api_key(
        self,
        user_id: str,
        name: str,
        permissions: Optional[Set[str]] = None,
        expires_days: Optional[int] = None,
        allowed_ips: Optional[List[str]] = None
    ) -> Tuple[str, ApiKey]:
        """Create new API key for user."""
        
        if user_id not in self.users:
            raise RedByteAiError(f"User not found: {user_id}")
        
        # Generate API key
        raw_key = secrets.token_urlsafe(32)
        key_hash = hashlib.sha256(raw_key.encode()).hexdigest()
        key_id = str(uuid.uuid4())
        
        expires_at = None
        if expires_days:
            expires_at = time.time() + (expires_days * 24 * 3600)
        elif self.policy.api_key_expiry_days > 0:
            expires_at = time.time() + (self.policy.api_key_expiry_days * 24 * 3600)
        
        api_key = ApiKey(
            key_id=key_id,
            key_hash=key_hash,
            user_id=user_id,
            name=name,
            permissions=permissions or set(),
            expires_at=expires_at,
            allowed_ips=allowed_ips or []
        )
        
        self.api_keys[key_id] = api_key
        
        # Add to user's API keys list
        user = self.users[user_id]
        user.api_keys.append(key_id)
        
        self._save_data()
        
        self._audit_log("api_key_created", f"API key created: {name}", user_id=user_id)
        return raw_key, api_key
    
    def create_session(
        self,
        user_id: str,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None
    ) -> Session:
        """Create new user session."""
        
        session_id = str(uuid.uuid4())
        expires_at = time.time() + (self.policy.session_timeout_minutes * 60)
        
        session = Session(
            session_id=session_id,
            user_id=user_id,
            expires_at=expires_at,
            ip_address=ip_address,
            user_agent=user_agent
        )
        
        self.sessions[session_id] = session
        
        self._audit_log("session_created", "Session created", user_id=user_id,
                      ip_address=ip_address)
        return session
    
    def verify_session(self, session_id: str) -> Optional[User]:
        """Verify and refresh session."""
        
        session = self.sessions.get(session_id)
        if not session or not session.is_active:
            return None
        
        # Check expiration
        if session.expires_at < time.time():
            session.is_active = False
            return None
        
        # Get user
        user = self.users.get(session.user_id)
        if not user or not user.is_active:
            session.is_active = False
            return None
        
        # Refresh session
        session.last_activity = time.time()
        session.expires_at = time.time() + (self.policy.session_timeout_minutes * 60)
        
        return user
    
    def check_permission(
        self,
        user: User,
        permission: str,
        api_key: Optional[ApiKey] = None
    ) -> bool:
        """Check if user has specific permission."""
        
        # Admin role has all permissions
        if user.role == UserRole.ADMIN or "*" in user.permissions:
            return True
        
        # Check user permissions
        if permission in user.permissions:
            return True
        
        # Check API key permissions if provided
        if api_key and permission in api_key.permissions:
            return True
        
        return False
    
    def _is_user_locked_out(self, username: str) -> bool:
        """Check if user is locked out due to failed login attempts."""
        
        failed_attempts = self.failed_logins.get(username, [])
        if len(failed_attempts) < self.policy.max_failed_logins:
            return False
        
        # Check if lockout has expired
        lockout_duration = self.policy.lockout_duration_minutes * 60
        latest_attempt = max(failed_attempts)
        
        return time.time() - latest_attempt < lockout_duration
    
    def _record_failed_login(self, username: str) -> None:
        """Record failed login attempt."""
        
        if username not in self.failed_logins:
            self.failed_logins[username] = []
        
        self.failed_logins[username].append(time.time())
        
        # Keep only recent attempts
        cutoff_time = time.time() - (self.policy.lockout_duration_minutes * 60)
        self.failed_logins[username] = [
            t for t in self.failed_logins[username] if t > cutoff_time
        ]
    
    def _clear_failed_logins(self, username: str) -> None:
        """Clear failed login attempts for user."""
        if username in self.failed_logins:
            del self.failed_logins[username]
    
    def _audit_log(
        self,
        event_type: str,
        description: str,
        user_id: Optional[str] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        success: bool = True,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """Log security audit event."""
        
        event = AuditEvent(
            event_id=str(uuid.uuid4()),
            user_id=user_id,
            event_type=event_type,
            description=description,
            ip_address=ip_address,
            user_agent=user_agent,
            success=success,
            metadata=metadata or {}
        )
        
        self.audit_log.append(event)
        
        # Keep only recent events
        retention_period = self.policy.audit_retention_days * 24 * 3600
        cutoff_time = time.time() - retention_period
        self.audit_log = [e for e in self.audit_log if e.timestamp > cutoff_time]
        
        # Log to file/database in production
        self.logger.info(f"AUDIT: {event_type} - {description} (User: {user_id}, IP: {ip_address})")
    
    def get_audit_events(
        self,
        user_id: Optional[str] = None,
        event_type: Optional[str] = None,
        hours: int = 24
    ) -> List[AuditEvent]:
        """Get audit events with optional filtering."""
        
        cutoff_time = time.time() - (hours * 3600)
        events = [e for e in self.audit_log if e.timestamp > cutoff_time]
        
        if user_id:
            events = [e for e in events if e.user_id == user_id]
        
        if event_type:
            events = [e for e in events if e.event_type == event_type]
        
        return sorted(events, key=lambda x: x.timestamp, reverse=True)

# Convenience functions
def create_security_manager(
    config: Optional[Dict[str, Any]] = None,
    storage_path: Optional[str] = None
) -> SecurityManager:
    """Create and configure security manager."""
    return SecurityManager(config, storage_path)

def generate_secure_key() -> str:
    """Generate secure random key."""
    return secrets.token_urlsafe(32)

def hash_api_key(api_key: str) -> str:
    """Hash API key for secure storage."""
    return hashlib.sha256(api_key.encode()).hexdigest() 