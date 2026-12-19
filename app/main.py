import uvicorn

from fastapi import FastAPI
from app.core.config import BASE_DIR, setting

app = FastAPI(title=setting.APP_NAME)



def main():
    uvicorn.run("app.main:app", reload=True, port=8000)

if __name__ == "__main__":
    main()