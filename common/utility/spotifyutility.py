# push to utility/spotify_util.py
import pandas as pd
import requests
import time

"""
to use this spptiofy api: 
we want to suggest user 
    (1) what song to add to palylist, or 
    (2) reccomend artist or 
    (3) provide any product link

First goal is to study users overall, this endpoint will play part doing so:
    
    ✔️ (1.1) https://api.spotify.com/v1/me/top/{type} 
        - get user top activity with track 
        Documentation : https://developer.spotify.com/documentation/web-api/reference/get-users-top-artists-and-tracks         
    ✔️ (1.2) https://api.spotify.com/v1/me/top/{type}    
        - get user top activity with artists 
        Documentation : https://developer.spotify.com/documentation/web-api/reference/get-users-top-artists-and-tracks        

    ✔️ (2) https://api.spotify.com/v1/me/following
        - get following artist
        Documentation : https://developer.spotify.com/documentation/web-api/reference/get-followed
    
    ✔️ (3) https://api.spotify.com/v1/me/albums
        - followed albumns
        Documentation :  https://developer.spotify.com/documentation/web-api/reference/get-users-saved-albums

    ✔️ (4) https://api.spotify.com/v1/me/tracks
        - users save track
        Documentation: https://developer.spotify.com/documentation/web-api/reference/get-users-saved-tracks        

Then we will see users activity progrwssive with time

    ❌ (1) https://api.spotify.com/v1/me/player
        - real time user playing
        Documentation : https://developer.spotify.com/documentation/web-api/reference/get-information-about-the-users-current-playback

    ❌ (2) https://api.spotify.com/v1/me/player/devices
        - user prefred device, smartphone or laptop or love to listen via tv
        Documentatipn : https://developer.spotify.com/documentation/web-api/reference/get-a-users-available-devices

    ✔️ (3) https://api.spotify.com/v1/me/player/recently-played
        - user playback histoey
        Documentation : https://developer.spotify.com/documentation/web-api/reference/get-recently-played

    ❌ (4) https://api.spotify.com/v1/me/player/queue
        - Users Queue
        Documentation : https://developer.spotify.com/documentation/web-api/reference/get-queue

    ✔️ (5) https://api.spotify.com/v1/me/playlists
        - Users Playlist
        Documemtation: https://developer.spotify.com/documentation/web-api/reference/get-a-list-of-current-users-playlists

    ✔️ Manually Pulled For Now 
        (6) https://api.spotify.com/v1/playlists/{playlist_id}/items
        - get the playlist items
        Documemtatopm : https://developer.spotify.com/documentation/web-api/reference/get-playlists-items
    
"""

class SpotifyUtility:
    def __init__(self, access_token: str):
        if not access_token:
            raise ValueError("Access token is required.")
        
        self.access_token = access_token

        self.header = {
            "Authorization" : f"Bearer {self.access_token}",
              }

    def get_user_profile(self):
        url = "https://api.spotify.com/v1/me"

        response = requests.get( url, headers=self.header, timeout=30 )
        response.raise_for_status()
        return response.json()

    def get_users_top_items(self, type):
        """
        'tracks' or 'artists'
        """
        url = f"https://api.spotify.com/v1/me/top/{type}"
        params = {  'time_range' : 'long_term',
                    'limit' : 50 }
        
        response = []
        with requests.session() as session:
            if self.header:
                session.headers.update( self.header )
                    
            while True:    
                res = session.get( url, params= params, timeout=30  )
                res.raise_for_status()

                data = res.json()

                data : dict 
                if data.get( 'items' ):
                    response.extend( data.get( 'items' ) )

                if not data.get( 'next' ):
                    break

                url = data.get( 'next' )
                params = None

        return response

    def get_users_following_artists( self ):
        url = "https://api.spotify.com/v1/me/following"
        params = { 'type' : 'artist', 'limit' : 50 }

        response = []
        with requests.session() as session:
            if self.header:
                session.headers.update( self.header )
                    
            while True:    
                res = session.get( url, params= params, timeout=30  )
                res.raise_for_status()

                data = res.json()
                data : dict = data.get( 'artists' )

                if data.get( 'items' ):
                    response.extend( data.get( 'items' ) )

                if not data.get( 'next' ):
                    break

                url = data.get( 'next' )
                params = None

        return response

    def get_users_saved_albums( self ):
        url = "https://api.spotify.com/v1/me/albums"
        params = { 'limit' : 50, 'offset' : 0 }

        response = []
        with requests.session() as session:
            if self.header:
                session.headers.update( self.header )
                    
            while True:    
                res = session.get( url, params= params )
                res.raise_for_status()
                data : dict = res.json()

                if data.get( 'items' ):
                    response.extend( data.get( 'items' ) )

                if not data.get( 'next' ):
                    break
                else:
                    url = data.get( 'next' )
                    params = None

        return response

    def get_users_saved_tracks( self ):
        url = "https://api.spotify.com/v1/me/tracks"
        params = { 'limit' : 50, 'offset' : 0 }

        response = []
        with requests.session() as session:
            if self.header:
                session.headers.update( self.header )
                    
            while True:    
                res = session.get( url, params= params )
                res.raise_for_status()
                data : dict = res.json()

                if data.get( 'items' ):
                    response.extend( data.get( 'items' ) )

                if not data.get( 'next' ):
                    break
                else:
                    url = data.get( 'next' )
                    params = None

        return response

    def get_playback_state( self, deprecated : bool = True):
        """
        add user-read-playback-state to auth scope
        """
        if deprecated:
            raise ValueError( 'Depreceated / Ignore this API' )        
        
        url = "https://api.spotify.com/v1/me/player"

        response = requests.get( url = url, headers=self.header)
        response.raise_for_status()
        if response is not None:
            response = response.json()
            
        else:
            print( response )
            response = {}

        return response

    def get_playback_device( self,  deprecated : bool = True):
        """
        add user-read-playback-state to auth scope
        """
        if deprecated:
            raise ValueError( 'Depreceated / Ignore this API' )
        
        url = "https://api.spotify.com/v1/me/player/devices"
        
        response = requests.get( url = url, headers=self.header)
        response.raise_for_status()
        if response is not None:
            response = response.json()

        else:
            print( response )
            response = {}

        return response

    def get_recently_played( self, time_str : str = None, before : bool = False  ):
        url = "https://api.spotify.com/v1/me/player/recently-played"
        
        params = { 'limit' : 50 }

        if time_str:
            date =  pd.to_datetime( time_str )
            ms = int( date.timestamp() * 1000 )

            if not before:    
                print( f'using passed str :{ms}' )
                params[ 'after'] = ms
            if before:
                print( 'using before params' )
                params[ 'before'] = ms
        else:
            print( '[args]: `before` is truth when time_str is NoneType' )
            ms = int( time.time() * 1000 )
            params[ 'before'] = ms

        response = []
        with requests.session() as session:
            if self.header:
                session.headers.update( self.header )
                                
            while True:    
                res = session.get( url, params= params, timeout=30 )
                res.raise_for_status()
                if res is not None:
                    data : dict = res.json()
            
                if data.get( 'items' ):
                    response.extend( data.get( 'items' ) )
            
                if not data.get( 'next' ):
                    break
                else:
                    url = data.get( 'next' )
                    params = None
            
        return response

    def get_users_queue( self ):
        """
        add scope ; - user-read-currently-playing
        """
        url = "https://api.spotify.com/v1/me/player/queue"

        response = requests.get( url = url,  headers=self.header )
        response.raise_for_status()

        if response is not None:
            return response.json()

        else:
            return {}

    def get_user_playlist( self ):
        url = "https://api.spotify.com/v1/me/playlists"
        params = { 'limit' : 50 }
        
        response = []
        with requests.session() as session:
            if self.header:
                session.headers.update( self.header) 

            while True:
                res = session.get( url = url, params = params, timeout=30 )
                res.raise_for_status()
                
                if res is not None and  res.json():
                    data : dict = res.json()
                    response.extend( data.get( 'items' )  )

                if not data.get( 'next '):
                    break

                else:
                    url = data.get( 'next ')
                    params = None
        
        return response

    def get_user_playlist_items(self, playlist_id : str):
        url = f"https://api.spotify.com/v1/playlists/{str( playlist_id )}/items"
        
        params = {
            #'fields' : 'items(added_at,added_by.id,track(name,href,album(name,href)))', 
            'limit' : 50,
            'offset' : 0
            }      

        response = []
        with requests.session() as session:
            if self.header:
                session.headers.update( self.header )

            while True:
                res = session.get( url = url , params = params, timeout=30 ) 
                res.raise_for_status()

                data : dict = res.json()

                if data.get( 'items' ):
                    response.extend( data.get('items') )

                if not data.get( 'next' ):
                    break 
                else:
                    url = data.get( 'next' )
                    params = None

                time.sleep( 15 )

        return response
