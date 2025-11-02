import os
from typing import List, Dict, Any, Optional
import requests
from loguru import logger

from .base import BaseProvider, APIEndpoint, QueryStep, QueryPlan
from ..models import ProviderCall

class SportsDBProvider(BaseProvider):
    def __init__(self):
        """Initialize the sports API provider with configuration."""
        self._name = "TheSportsDB"
        self.base_url = "https://www.thesportsdb.com/api"
        self.api_key = os.getenv("SPORTS_API_KEY", "123")  # Default for testing
        
        self._endpoints = {
            "search_team": APIEndpoint(
                "/v1/json/{api_key}/searchteams.php",
                "Search for a sports team by name",
                {"t": "team_name"},
                "search",
                {"teams": [{"idTeam": "123", "strTeam": "Team Name"}]}
            ),
            "search_events": APIEndpoint(
                "/v1/json/{api_key}/searchevents.php",
                "Search for an event by title",
                {"e": "event_name"},
                "search",
                {"events": [{"idEvent": "456", "strEvent": "Team1 vs Team2"}]}
            ),
            "lookup_event": APIEndpoint(
                "/api/v1/json/{api_key}/lookupevent.php",
                "Get details for a specific event/game",
                {"id": "event_id"},
                "lookup",
                {"events": [{"strEvent": "Team1 vs Team2", "intHomeScore": "2", "intAwayScore": "1"}]}
            ),
            "team_next_events": APIEndpoint(
                "/v1/json/{api_key}/eventsnext.php",
                "Get upcoming games for a team",
                {"id": "team_id"},
                "schedule",
                {"events": [{"strEvent": "Upcoming Game", "dateEvent": "2025-11-05"}]}
            ),
            "team_last_events": APIEndpoint(
                "/v1/json/{api_key}/eventslast.php",
                "Get recent games for a team",
                {"id": "team_id"},
                "schedule",
                {"events": [{"strEvent": "Last Game", "dateEvent": "2025-10-30", "intHomeScore": "3", "intAwayScore": "2"}]}
            )
        }

    @property
    def name(self) -> str:
        return self._name

    @property
    def endpoints(self) -> Dict[str, APIEndpoint]:
        return self._endpoints

    def generate_query_plan(self, query: str) -> Optional[QueryPlan]:
        """Generate a sequence of API calls needed to answer the query using LLM."""
        # Get planning prompt
        prompt = self.get_llm_planning_prompt(query)

        print(f"\n\nPrompt: {prompt}")
        
        # Get plan from LLM
        llm_response = self._llm_planning(query, prompt)

        print(f"\n\nLLM Response: {llm_response}")
        
        if not llm_response["can_handle"]:
            return None
            
        # Convert LLM plan into QueryStep objects
        steps = []
        for step in llm_response["steps"]:
            endpoint = self.endpoints.get(step["name"])
            if not endpoint:
                logger.warning(f"LLM suggested unknown endpoint: {step['endpoint']}")
                continue
                
            steps.append(QueryStep(
                endpoint=endpoint,
                parameters=step["parameters"],
                description=step["description"],
                expected_output=step["expected_output"]
            ))
            
        if not steps:
            return None
            
        return QueryPlan(
            steps=steps,
            confidence=llm_response["confidence"],
            reasoning=llm_response["reasoning"]
        )

    def _llm_planning(self, query: str, prompt: str) -> Dict:
        """Use OpenAI to generate a query plan."""
        import os
        import json
        import openai
        
        openai.api_key = os.getenv("OPENAI_API_KEY")
        
        system_prompt = """You are a query planning system for a sports API.
        Your task is to analyze user queries and create step-by-step API call plans.
        You must respond in valid JSON format with the following structure:
        {
            "can_handle": boolean,
            "confidence": float,  // 0.0 to 1.0
            "reasoning": string,
            "steps": [{
                "name": string,
                "endpoint": string,  // must match available endpoints
                "parameters": object,
                "description": string,
                "expected_output": string
            }]
        }
        
        Only use endpoints that are listed in the API documentation.
        Parameter values should be extracted from the query or marked as placeholders.
        IMPORTANT: When an API call depends on the result of a previous call:
        - For team IDs, use 'TEAM_ID' as the parameter value
        - For event IDs, use 'EVENT_ID' as the parameter value
        Never use hardcoded IDs in dependent API calls.
        Confidence should reflect how well the available endpoints can answer the query."""
        
        try:
            print("\n[DEBUG] About to call OpenAI API")
            print(f"[DEBUG] API Key starts with: {openai.api_key[:8]}...")
            
            response = openai.ChatCompletion.create(
                model="gpt-4",  # Using GPT-4 for better reasoning
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.1,  # Low temperature for consistent, focused responses
                max_tokens=1000
            )

            print(f"\n[DEBUG] Raw OpenAI Response: {response}")
            
            # Parse the response
            content = response['choices'][0]['message']['content']
            print(f"\n[DEBUG] Content to parse: {content}")
            
            plan = json.loads(content)
            
            # Validate response structure
            required_fields = ["can_handle", "confidence", "reasoning"]
            if plan["can_handle"]:
                required_fields.append("steps")
                
            for field in required_fields:
                if field not in plan:
                    raise ValueError(f"Missing required field: {field}")
                    
            if plan["can_handle"]:
                for step in plan["steps"]:
                    if not all(k in step for k in ["endpoint", "parameters", "description", "expected_output"]):
                        raise ValueError("Invalid step structure")
                        
            return plan
            
        except Exception as e:
            print(f"\n[DEBUG] Error in LLM planning: {str(e)}")
            print(f"[DEBUG] Error type: {type(e)}")
            import traceback
            print(f"[DEBUG] Traceback: {traceback.format_exc()}")
            return {"can_handle": False, "confidence": 0.0, "reasoning": f"Error in query planning: {str(e)}"}

    def execute_query(self, query: str) -> List[ProviderCall]:
        """Execute the generated query plan"""
        plan = self.generate_query_plan(query)
        if not plan:
            raise ValueError("No query plan available")

        calls = []
        context = {}  # Store intermediate results

        for step in plan.steps:
            # Replace placeholders with actual values from context
            params = {
                k: context.get(v, v) if isinstance(v, str) else v
                for k, v in step.parameters.items()
            }

            endpoint = step.endpoint.path.format(api_key=self.api_key)
            url = f"{self.base_url}{endpoint}"

            try:
                response = requests.get(url, params=params)
                response.raise_for_status()
                data = response.json()

                # Store results in context for next steps
                if step.endpoint == self.endpoints["search_team"] and data.get("teams"):
                    context["TEAM_ID"] = data["teams"][0]["idTeam"]

                calls.append(ProviderCall(
                    provider=self.name,
                    endpoint=endpoint,
                    parameters=params,
                    response=data,
                    step_description=step.description
                ))

            except requests.RequestException as e:
                logger.error(f"API call failed: {e}")
                raise

        return calls

    def is_response_sufficient(self, calls: List[ProviderCall], original_query: str) -> tuple[bool, str]:
        """Use LLM to determine if the response contains sufficient information to answer the query."""
        if not calls:
            return False, "No API calls were made"

        last_call = calls[-1]

        # Prepare prompt for LLM
        system_prompt = """
        You are a sports data interpreter. Your task is to:
        1. Check if the API response has the specific information needed to answer the query
        2. If it does, format a clear, concise answer focusing only on what was asked
        3. If it doesn't, explain what information is missing

        For game scores:
        - Use intHomeScore and intAwayScore for the final score
        - Include team names (strHomeTeam, strAwayTeam) to provide context
        - Include the date (dateEvent) if it's a past game

        Respond with a JSON object containing:
        {
            "is_sufficient": boolean,
            "final_answer": string  // Either the answer or explanation of what's missing
        }
        """

        user_prompt = f"""
        Original Query: {original_query}
        API Response: {last_call.response}

        Focus on these questions:
        1. Does the response contain the specific data points needed for this query?
        2. Is this the most recent game data for the team in question?
        3. Can you form a clear, direct answer to the original query using just this data?

        Format your answer to be concise and directly address the query.
        """

        try:
            import openai
            import json

            response = openai.ChatCompletion.create(
                model="gpt-4",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.1
            )

            content = response['choices'][0]['message']['content']
            evaluation = json.loads(content)
            
            ##logger.info(f"Response sufficiency evaluation: {evaluation['reasoning']}")
            return evaluation['is_sufficient'], evaluation['final_answer']

        except Exception as e:
            logger.error(f"Error in LLM evaluation: {e}")
            # Fallback to basic check if LLM fails
            has_data = bool(last_call.response.get('results') or 
                          last_call.response.get('teams') or 
                          last_call.response.get('events'))
            return has_data, "Basic data check passed" if has_data else "No relevant data found"

    def format_response(self, calls: List[ProviderCall]) -> str:
        """Format the API responses into a user-friendly answer"""
        last_call = calls[-1]
        
        # Handle results field (from events API)
        if "results" in last_call.response:
            events = last_call.response["results"]
            if not events:
                return "No events found."
                
            event = events[0]  # Most recent event
            return (
                f"Game: {event.get('strEvent')}\n"
                f"Date: {event.get('dateEvent')}\n"
                f"Final Score: {event.get('strHomeTeam')} {event.get('intHomeScore')} - "
                f"{event.get('strAwayTeam')} {event.get('intAwayScore')}\n"
                f"Venue: {event.get('strVenue')}, {event.get('strCity')}"
            )
        
        # Handle events field (fallback)
        elif "events" in last_call.response:
            events = last_call.response["events"]
            if not events:
                return "No events found."
                
            event = events[0]
            return (f"Game: {event.get('strEvent')}\n"
                   f"Date: {event.get('dateEvent')}\n"
                   f"Score: {event.get('intHomeScore', 'TBD')} - {event.get('intAwayScore', 'TBD')}")

        return "Unable to format response"
