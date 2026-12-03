# spotify WEB APIs designing, start off bright:
# 1 - Client Design

from config.spotifyconfig import CLIENT_ID, CLIENT_SECRET, REDIRECT_URI
import requests
import pandas as pd
import random
import string
import base64
import time
import json
import os

class ClientAuth:
    def __init__(self):
        self.client_id = CLIENT_ID
        self.client_secret = CLIENT_SECRET
        self.redirect_uri = REDIRECT_URI

    def authorize(self):
        url = "https://accounts.spotify.com/authorize?"
        
        response_type =  "code"
        
        client_id = self.client_id

        scope = 'user-read-private user-read-email user-follow-read playlist-read-private user-read-playback-position user-top-read user-read-recently-played user-library-read'
            
        redirect_uri = self.redirect_uri

        state = ''.join(random.choices(string.ascii_uppercase + string.digits, k=16))

        return url + "response_type=" + response_type + "&client_id=" + client_id + "&scope=" + scope + "&redirect_uri=" + redirect_uri + "&state=" + state

    def get_access_token_by_code(self, state : str, code : str):
        if not state:
            raise ValueError("State parameter is missing or invalid.")
        
        url = "https://accounts.spotify.com/api/token"
        code = code
        redirect_uri = self.redirect_uri
        grant_type = "authorization_code"

        headers = {
            "content-type" : "application/x-www-form-urlencoded",
            "Authorization" : "Basic " + base64.b64encode(f"{self.client_id}:{self.client_secret}".encode()).decode() 
        }

        params = {
            "code" : code,
            "redirect_uri" : redirect_uri,
            "grant_type" : grant_type
        }

        response = requests.post( url, headers=headers, params=params )
        print( response.status_code )
        print( response.json() )

    def init_table(self):
        direct = '@MeTools/spotify_kit.json'
        stat = os.stat( direct )
        time = int(stat.st_mtime)

        with open( direct, 'r') as f:
            data = json.load(f)
            data['expires_at'] = time + data.get('expires_in', 3600)

        df = pd.json_normalize( data )
        """
        then do this:
        def mysql_client( local = False):
            if local:
                engine = MysqlClient().retry_engine( user_package='izzo', database='raw' )
            if not local:
                engine = MysqlClient().engine( user_package='izzo', database='raw' )
    
            return MySQL( engine )
        
        from common.connection.spotify import ClientAuth
        mysql = mysql_client( local=True )
        df = ClientAuth().init_table()

        mysql.load_df_to_table( df, 'spotify_tokens', if_exists='append' )
        """
        return df

class SpotifyClient:
    def __init__(self, mysqlclient ):
        self.client_id = CLIENT_ID
        self.client_secret = CLIENT_SECRET
        self.redirect_uri = REDIRECT_URI
        self.mysqlclient = mysqlclient

    def get_stored_token(self ):
        query = """
        SELECT 
            access_token, refresh_token,  expires_at as age 
        FROM spotify_tokens 
        ORDER BY cast( left( unique_timestamp , 19 ) as datetime) DESC LIMIT 1;
        """
        if callable( self.mysqlclient.query_to_df ):
            df : pd.DataFrame 
            df = self.mysqlclient.query_to_df( query )
            
            if int( time.time() ) >= ( df['age'].iloc[0] - 60 ):
                print( 'token_expired : execute refresh' )
                return 0, df['refresh_token'].iloc[0]
            else:
                return 1, df['access_token'].iloc[0]
            
        else:
            raise ValueError( 'mysqlclient is not callable or does not have query_to_df method' )

    def refresh_access_token(self, refresh_token : str):
        url = "https://accounts.spotify.com/api/token"

        raw_creds = f"{self.client_id}:{self.client_secret}".encode("utf-8")
        encoded_creds = base64.b64encode(raw_creds).decode("ascii")

        headers = {
            "Authorization": f"Basic {encoded_creds}", 
            "content-type" : "application/x-www-form-urlencoded" 
            }

        body = {
                "grant_type" : "refresh_token",
                "refresh_token" : refresh_token
            }

        response = requests.post( url, headers=headers, data=body )
        print( response.status_code )
        # print( response.json() )
        res = response.json()
        res['refresh_token'] = refresh_token

        return res

    def check_token(self):
        code, token = self.get_stored_token()
        if code == 1:
            return token

        if code == 0:
            return self.refresh_access_token( token )

    def store_token( self , code):
        if isinstance( code, dict ):
            data = code        
            
            data['expires_at'] = int( time.time()) + data.get('expires_in', 3600)

            df = pd.json_normalize( data )

            if callable( self.mysqlclient.load_df_to_table ):
                try:
                    self.mysqlclient.load_df_to_table( df, 'spotify_tokens', if_exists='append' )
                except Exception as e:
                    print( f"Error storing token: {e}" )
                    backup_table = f"spotify_tokens_backup_{int(time.time())}"
                    self.mysqlclient.load_df_to_table( df, backup_table, if_exists='append' )
            return data.get( 'access_token', None )

        if isinstance( code, str ):
            return code

    def build_client(self):
        token = self.check_token()
        access_token = self.store_token( token )
        return access_token

"""
def framework_for_dags():
    # 1 - Check if token is valid
    # 2 - If not, refresh token
    # 3 - Store new token in database
    # 4 - Return token for use in API calls
    token = self.check_token()
    access_token = store_token( token )
"""
