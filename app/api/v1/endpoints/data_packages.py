
from fastapi import APIRouter
from app.core.models import DataPackage

router = APIRouter()

@router.get('/dataPackages' , response_model=DataPackage)
def get_data_packages():
    pass