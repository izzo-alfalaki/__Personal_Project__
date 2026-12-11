from config.config import *

x = get_json( 'genai' )
print( x )

spotify_project = x.get( "Spotify x Gemini Project" ).get( "API_KEY" )
spotify_project_id = x.get( "Spotify x Gemini Project" ).get( "PROJECT_ID" )

lark_project = x.get( "Lark x Gemini Project" ).get( "API_KEY" )
lark_project_id = x.get( "Spotify x Gemini Project" ).get( "PROJECT_ID" )

github_project = x.get( "GitHub x Gemini Project" ).get( "API_KEY" )
github_project_id = x.get( "Spotify x Gemini Project" ).get( "PROJECT_ID" )
