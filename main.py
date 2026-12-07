from fastapi import FastAPI
from pydantic import BaseModel

from metro_agent import run_agent
from fastapi.responses import RedirectResponse

app = FastAPI(title="地铁站分析 Agent")

class AskRequest(BaseModel):
    question: str

@app.get("/hello")
def hello():
    return {"message":"你好，服务起来了"}

@app.post("/ask")
def ask(req:AskRequest):
    answer = run_agent(req.question,verbose=False)
    return {"question":req.question,"answer":answer}

@app.get("/")
def root():
    return RedirectResponse(url="/docs")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
