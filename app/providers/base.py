from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional
from dataclasses import dataclass
from loguru import logger

from ..models import ProviderCall

@dataclass
class APIEndpoint:
    path: str
    description: str
    parameters: Dict[str, str]
    category: str
    example_response: Optional[Dict] = None

@dataclass
class QueryStep:
    endpoint: APIEndpoint
    parameters: Dict[str, str]
    description: str
    expected_output: str

class QueryPlan:
    def __init__(self, steps: List[QueryStep], confidence: float, reasoning: str):
        self.steps = steps
        self.confidence = confidence
        self.reasoning = reasoning

class BaseProvider(ABC):
    @property
    @abstractmethod
    def name(self) -> str:
        """Return the name of the provider."""
        pass

    @property
    @abstractmethod
    def endpoints(self) -> Dict[str, APIEndpoint]:
        """Return the available API endpoints."""
        pass

    def get_api_documentation(self) -> str:
        """Generate API documentation string for LLM consumption"""
        docs = [f"Available {self.name} API Endpoints:"]
        
        for endpoint_name, endpoint in self.endpoints.items():
            params = ", ".join([f"{k}: {v}" for k, v in endpoint.parameters.items()])
            docs.append(f"\nName: {endpoint_name}:")
            docs.append(f"  Path: {endpoint.path}")
            docs.append(f"  Description: {endpoint.description}")
            docs.append(f"  Parameters: {params}")
            docs.append(f"  Category: {endpoint.category}")
            if endpoint.example_response:
                docs.append(f"  Example Response: {endpoint.example_response}")
            
        return "\n".join(docs)

    def get_llm_planning_prompt(self, query: str) -> str:
        """Generate prompt for LLM query planning"""
        return f"""Given the following API documentation and user query, generate a plan to answer the query.
        Break down complex queries into a sequence of API calls.
        
        {self.get_api_documentation()}
        
User Query: {query}

Provide your response in the following format:
1. Can this query be answered using these APIs? (yes/no)
2. Confidence score (0.0 to 1.0)
3. Reasoning for your decision
4. If yes, list the sequence of API calls needed:
   - Endpoint name
   - Endpoint to use
   - Parameters to provide
   - What information we expect to get
   - How this information will be used"""

    @abstractmethod
    def generate_query_plan(self, query: str) -> Optional[QueryPlan]:
        """Generate a sequence of API calls needed to answer the query using LLM."""
        pass
        
    def can_handle_query(self, query: str) -> bool:
        """Determine if this provider can handle the given query."""
        return self.generate_query_plan(query) is not None
        
    @abstractmethod
    def execute_query(self, query: str) -> List[ProviderCall]:
        """Execute the query plan and return the provider call details."""
        pass
        
    @abstractmethod
    def is_response_sufficient(self, calls: List[ProviderCall]) -> bool:
        """Determine if the responses sufficiently answer the query."""
        pass
        
    @abstractmethod
    def format_response(self, calls: List[ProviderCall]) -> str:
        """Format the responses into a user-friendly string."""
        pass
