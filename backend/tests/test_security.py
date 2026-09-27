from app.core.security import hash_password, verify_password, create_access_token, decode_token
from app.core.config import Settings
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

def test_hosted_redis_settings_build_tls_url_with_escaped_credentials():
    settings = Settings(
        mongodb_uri='mongodb://localhost/test',
        redis_url='redis://redis:6379/0',
        redis_host='cache.example.test',
        redis_port=16064,
        redis_username='default',
        redis_password='p@ss/word',
        redis_tls=True,
        jwt_secret_key='test-only-secret',
        mesh_gateway_shared_secret='test-only-secret',
    )
    assert settings.redis_connection_url == 'rediss://default:p%40ss%2Fword@cache.example.test:16064/0'

def test_compose_redis_url_is_used_without_host_override():
    settings = Settings(
        mongodb_uri='mongodb://localhost/test',
        redis_url='redis://redis:6379/0',
        jwt_secret_key='test-only-secret',
        mesh_gateway_shared_secret='test-only-secret',
    )
    assert settings.redis_connection_url == 'redis://redis:6379/0'
