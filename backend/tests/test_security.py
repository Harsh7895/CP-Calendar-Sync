import uuid

from app.core.security import create_access_token, decode_token, decrypt_token, encrypt_token


def test_encrypt_decrypt_roundtrip():
    plaintext = "1//0gExampleRefreshToken"
    ciphertext = encrypt_token(plaintext)
    assert ciphertext != plaintext
    assert decrypt_token(ciphertext) == plaintext


def test_access_token_roundtrip():
    user_id = uuid.uuid4()
    token = create_access_token(user_id)
    payload = decode_token(token)
    assert payload is not None
    assert payload["sub"] == str(user_id)
    assert payload["type"] == "access"


def test_decode_invalid_token_returns_none():
    assert decode_token("not-a-real-token") is None
