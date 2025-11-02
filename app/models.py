from typing import List, Dict, Any, Optional
from pydantic import BaseModel

class UserQuery(BaseModel):
    text: str

class ProviderCall(BaseModel):
    provider: str
    endpoint: str
    parameters: Dict[str, Any]
    response: Any
    step_description: str

class QueryPlanStep(BaseModel):
    endpoint_name: str
    description: str
    parameters: Dict[str, Any]
    expected_output: str

class QueryPlanResponse(BaseModel):
    can_handle: bool
    confidence: float
    steps: List[QueryPlanStep]
    reasoning: str

class AgentResponse(BaseModel):
    query: str
    providers_attempted: List[str]
    query_plans: List[QueryPlanResponse]
    api_calls: List[ProviderCall]
    final_answer: str
    reasoning_trace: List[str]
