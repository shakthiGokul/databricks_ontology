import uvicorn

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles


from app.config import BASE_DIR, setting

app = FastAPI(title=setting.APP_NAME)



@app.get("/heath" , tags=["health"])
def health():
    return {"status":"app is running"}

def main():
    uvicorn.run("server.main:app" , reload=True)

if __name__ == "__main__":
    main()    