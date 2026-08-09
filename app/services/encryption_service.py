# app/services/encryption_service.py
import os
from cryptography.fernet import Fernet

_fernet = Fernet(os.environ["WEBHOOK_ENCRYPTION_KEY"].encode())


def encrypt_secret(plaintext: str) -> str:
    return _fernet.encrypt(plaintext.encode()).decode()


def decrypt_secret(ciphertext: str) -> str:
    return _fernet.decrypt(ciphertext.encode()).decode()