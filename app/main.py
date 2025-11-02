from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from loguru import logger

from .agent import SportsAgent
from .models import UserQuery, AgentResponse

app = FastAPI(title="Sports Agent API")
agent = SportsAgent()

class QueryRequest(BaseModel):
    query: str

@app.post("/query", response_model=AgentResponse)
async def process_query(request: QueryRequest):
    """
    Process a sports-related query using the ReAct agent.
    """
    try:
        response = agent.process_query(request.query)
        print(f"ky response: {response}")
        return response
    except Exception as e:
        logger.error(f"Error processing query: {e}")
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
