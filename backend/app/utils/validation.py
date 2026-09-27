import re
from fastapi import HTTPException

def sanitize_text(value: str, max_length: int = 1000) -> str:
    value = value.strip()
    if len(value) > max_length:
        raise HTTPException(status_code=422, detail='Text input is too long')
    return value

def reject_nosql_keys(value):
    if isinstance(value, dict):
        out = {}
        for key, item in value.items():
            if key.startswith('$') or '.' in key:
                raise HTTPException(status_code=422, detail='Invalid document key')
            out[key] = reject_nosql_keys(item)
        return out
    if isinstance(value, list):
        return [reject_nosql_keys(x) for x in value]
    return value
