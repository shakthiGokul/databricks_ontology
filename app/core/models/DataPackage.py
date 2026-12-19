
from pydantic import BaseModel

class DataPackageModel(BaseModel):
    datapackage_id:str
    datapackage_name:str
    description:str
    datapackage_type:str
    sql_logic:str