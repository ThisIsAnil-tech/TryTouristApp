from app.core.security import hash_password, verify_password, create_access_token, decode_token
from experiments.runner import list_experiments

def test_password_roundtrip():
    h=hash_password('StrongPassword123!')
    assert verify_password('StrongPassword123!', h)
    assert not verify_password('WrongPassword', h)

def test_access_token_type():
    token=create_access_token('usr-test','tourist')
    payload=decode_token(token,'access')
    assert payload['sub']=='usr-test'

def test_experiment_catalog_has_fifteen_entries():
    catalog=list_experiments()
    assert len(catalog)==15
    assert [item['experiment_no'] for item in catalog]==list(range(1,16))
    assert catalog[7]['name']=='Secure authentication'
