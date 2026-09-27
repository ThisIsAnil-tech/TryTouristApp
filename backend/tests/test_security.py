from app.core.security import hash_password, verify_password, create_access_token, decode_token

def test_password_roundtrip():
    h=hash_password('StrongPassword123!')
    assert verify_password('StrongPassword123!', h)
    assert not verify_password('WrongPassword', h)

def test_access_token_type():
    token=create_access_token('usr-test','tourist')
    payload=decode_token(token,'access')
    assert payload['sub']=='usr-test'
