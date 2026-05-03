from fastapi import APIRouter, Depends, UploadFile, File, HTTPException
from sqlalchemy.orm import Session
from jose import jwt, JWTError
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from app.database import get_db
from app.models.session import Material
from app.services.rag import index_document, query_documents
from pydantic import BaseModel
from typing import List
import os, shutil

router = APIRouter(prefix="/ai", tags=["ai"])
bearer = HTTPBearer()
SECRET_KEY = os.getenv("SECRET_KEY", "secret")
ALGORITHM = os.getenv("ALGORITHM", "HS256")
UPLOAD_DIR = "./uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

def get_current_user_id(creds: HTTPAuthorizationCredentials = Depends(bearer)):
    try:
        payload = jwt.decode(creds.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        return int(payload.get("sub"))
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")

class QueryRequest(BaseModel):
    query: str
    file_ids: List[int] = []

@router.post("/upload")
async def upload_material(
    file: UploadFile = File(...),
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    file_path = os.path.join(UPLOAD_DIR, f"{user_id}_{file.filename}")
    with open(file_path, "wb") as f:
        shutil.copyfileobj(file.file, f)

    material = Material(
        user_id=user_id,
        filename=file.filename,
        file_path=file_path,
        is_indexed=False
    )
    db.add(material)
    db.commit()
    db.refresh(material)

    indexed = index_document(file_path, user_id, material.id)
    print(f"Indexing result for {file.filename}: {indexed}")

    if indexed:
        material.is_indexed = True
        db.commit()
        db.refresh(material)

    return {
        "id": material.id,
        "filename": material.filename,
        "is_indexed": material.is_indexed,
        "status": "indexed" if indexed else "failed"
    }

@router.get("/materials")
def get_materials(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    materials = db.query(Material).filter(Material.user_id == user_id).all()
    return {"materials": [
        {
            "id": m.id,
            "filename": m.filename,
            "is_indexed": m.is_indexed,
            "course": m.course,
            "created_at": str(m.created_at) if m.created_at else None,
            "status": "indexed" if m.is_indexed else "processing"
        }
        for m in materials
    ]}

@router.delete("/materials/{material_id}")
def delete_material(
    material_id: int,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    material = db.query(Material).filter(
        Material.id == material_id,
        Material.user_id == user_id
    ).first()
    if not material:
        raise HTTPException(status_code=404, detail="Material not found")
    if os.path.exists(material.file_path):
        os.remove(material.file_path)
    db.delete(material)
    db.commit()
    return {"message": "Material deleted", "id": material_id}

@router.post("/query")
def query_ai(
    body: QueryRequest,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    result = query_documents(body.query, user_id)
    return {
        "answer": result["answer"],
        "sources": result["sources"]
    }