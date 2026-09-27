from fastapi import APIRouter, Depends
from app.api.deps import get_db, get_current_user
from app.schemas.user import EmergencyContactCreate, EmergencyContactResponse
from app.utils.ids import new_id
from app.utils.time import utcnow
from app.utils.validation import sanitize_text

router = APIRouter(prefix='/users', tags=['Users'])

@router.post('/me/contacts', response_model=EmergencyContactResponse)
async def add_contact(payload: EmergencyContactCreate, user=Depends(get_current_user), db=Depends(get_db)):
    doc = {'id': new_id('contact'), 'user_id': user['public_id'], 'name': sanitize_text(payload.name, 100), 'phone': payload.phone, 'relationship': sanitize_text(payload.relationship, 50), 'created_at': utcnow()}
    await db.emergency_contacts.insert_one(doc)
    return {k: doc[k] for k in ['id','name','phone','relationship']}

@router.get('/me/contacts')
async def list_contacts(user=Depends(get_current_user), db=Depends(get_db)):
    return [x async for x in db.emergency_contacts.find({'user_id': user['public_id']}, {'_id':0})]
