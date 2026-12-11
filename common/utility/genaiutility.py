from google.genai import types
from pydantic import BaseModel
from google import genai
import pandas as pd
import json

class SuggestedSong(BaseModel):
    song_title : str
    artist : str
    genre : str
    desired_playlist : str
    reason : str

class GenAI:
    def __init__(self, client : genai.Client ):
        self.client = client 

    def generate_content( self, prompt, return_df : type[BaseModel] = None ):
        config = types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=list[ return_df ] 
                    )  

        if not return_df:
            response = self.client.models.generate_content(
                model = 'gemini-3.5-flash-lite', contents = prompt
            )

            return response

        if return_df:
            response = self.client.models.generate_content(
                model = 'gemini-3.5-flash-lite', 
                contents = prompt,
                config = config 
                )

            if not response or response is None:
                raise TypeError( 'response is None-type or not response' )

            return response

    def mime_response( self, response, text : bool = False ):
        usage = response.usage_metadata
        usage_dict = \
        { 
            "Input (prompt)" : usage.prompt_token_count,
            "Output (candidates)" : usage.candidates_token_count,
            "Thoughts": usage.thoughts_token_count,
            "Total" : usage.total_token_count
        }
        
        if text:
            res = response.text
        
        if not text:
            res = json.loads( response.text )
            
        return res, usage_dict 


