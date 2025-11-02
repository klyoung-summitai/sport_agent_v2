from typing import List
from loguru import logger

from .models import UserQuery, AgentResponse, ProviderCall, QueryPlanResponse, QueryPlanStep
from .providers.base import BaseProvider
from .providers.sports_db_provider import SportsDBProvider

class SportsAgent:
    def __init__(self):
        """Initialize the ReAct sports agent with available providers."""
        self.providers: List[BaseProvider] = [
            SportsDBProvider(),
            # Add more providers here as needed
        ]
        
    def process_query(self, query: str) -> AgentResponse:
        """
        Process a user query using the ReAct loop with LLM-based query planning:
        1. Each provider's LLM generates a query plan
        2. Select best plan based on confidence and reasoning
        3. Execute the selected plan
        4. Reflect on whether the answer is sufficient
        """
        user_query = UserQuery(text=query)
        providers_attempted = []
        api_calls = []
        query_plans = []
        reasoning_trace = []
        
        # Get query plans from all providers using their LLMs
        for provider in self.providers:
            plan = provider.generate_query_plan(query)
            if not plan:
                reasoning_trace.append(
                    f"Provider {provider.name} cannot generate a plan for this query."
                )
                continue
                
            providers_attempted.append(provider.name)
            query_plans.append(QueryPlanResponse(
                can_handle=True,
                confidence=plan.confidence,
                steps=[QueryPlanStep(
                    endpoint_name=step.endpoint.path,
                    description=step.description,
                    parameters=step.parameters,
                    expected_output=step.expected_output
                ) for step in plan.steps],
                reasoning=plan.reasoning
            ))
            
            reasoning_trace.append(
                f"Provider {provider.name} proposed plan:\n" +
                f"Confidence: {plan.confidence}\n" +
                f"Reasoning: {plan.reasoning}\n" +
                "Steps:\n" + "\n".join(
                    f"- {s.description} (using {s.endpoint.path})"
                    for s in plan.steps
                )
            )
            
        if not query_plans:
            return AgentResponse(
                query=query,
                providers_attempted=providers_attempted,
                query_plans=[],
                api_calls=[],
                final_answer="No provider could generate a plan for this query.",
                reasoning_trace=reasoning_trace
            )
            
        # Select best plan based on confidence and reasoning quality
        best_plan_response = max(query_plans, key=lambda x: x.confidence)
        best_provider = next(p for p in self.providers 
                           if p.name == providers_attempted[query_plans.index(best_plan_response)])
        
        reasoning_trace.append(
            f"Selected {best_provider.name}'s plan with confidence {best_plan_response.confidence}\n" +
            f"Reasoning: {best_plan_response.reasoning}"
        )
        
        # Execute the selected plan
        try:
            api_calls = best_provider.execute_query(query)
            
            # Observe & Reflect on results
            sufficient, possible_answer = best_provider.is_response_sufficient(api_calls, query)
            if sufficient:
                final_answer = possible_answer
                reasoning_trace.append(
                    f"Successfully executed plan and got answer from {best_provider.name}\n" +
                    "API calls made:\n" + "\n".join(
                        f"- {call.step_description}: {call.endpoint}"
                        for call in api_calls
                    )
                )
            else:
                final_answer = "Could not get a sufficient answer from the selected provider."
                reasoning_trace.append(
                    f"Plan execution completed but response from {best_provider.name} " +
                    "was insufficient to answer the query."
                )
                
        except Exception as e:
            logger.error(f"Error executing plan with provider {best_provider.name}: {e}")
            final_answer = f"Error occurred while processing query: {str(e)}"
            reasoning_trace.append(f"Error occurred with {best_provider.name}: {str(e)}")
            
        return AgentResponse(
            query=query,
            providers_attempted=providers_attempted,
            query_plans=query_plans,
            api_calls=api_calls,
            final_answer=final_answer,
            reasoning_trace=reasoning_trace
        )
