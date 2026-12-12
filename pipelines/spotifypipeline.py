from common.connection.spotify import SpotifyClient
from common.utility.spotifyutility import SpotifyUtility

from common.utility.mysqlutility import MySQL
from common.connection.mysql import MysqlClient

from common.utility.bigqueryutility import BigQuery
from common.connection.gcpclient import GcpClient

from common.utility.genaiutility import GenAI, SuggestedSong

import pandas as pd
import time
import json

class Runner:
    def __init__(self, local = False):
        if local:
            engine = MysqlClient().retry_engine( user_package='izzo', database='raw' )
        if not local:
            engine = MysqlClient().engine( user_package='izzo', database='raw' )
    
        self.mysql = MySQL( engine )

        spotify_client = SpotifyClient( mysqlclient= self.mysql )
        self.tokens : dict = spotify_client.build_client()
        
class Extract():
    def __init__(self, runner):
        self.runner = runner or Runner()

    def extract(self, endpoint: str, **kwargs ) -> pd.DataFrame:
        all_data = []
        for user, access_token in self.runner.tokens.items():
            print( f"extracting for user : {user}" )
        
            fx = getattr( SpotifyUtility(access_token= access_token), endpoint, None)
            if not callable(fx):
                raise AttributeError( f"'{type(SpotifyUtility).__name__}' has no callable endpoint :'{endpoint}'" )

            try:
                data = fx(**kwargs) if kwargs else fx()
            except Exception as e:
                print( f"response not convertable to dataframe : [  {e} ]")            
                data = {}
                
            if data:
                df = pd.json_normalize(data)
                    
                trunc = pd.DataFrame()
                trunc['rows'] = [ i for i in range(1, ( len(df) + 1), 1) ]
                trunc[ 'client_unique_id' ] = user
                trunc = trunc.drop( columns='rows' )

                col = [ c for c in df.columns ]
                trunc[ col ] = df[ col ]

                df = trunc
                all_data.append( df )

            else:
                all_data.append( pd.DataFrame() )

        return pd.concat( all_data )

    def extract_top_artist( self ): 
        return self.extract( 'get_users_top_items', type = 'artists' )

    def extract_top_tracks( self ):
        return self.extract( 'get_users_top_items', type = 'tracks' )

    def extract_following( self ):
        return self.extract( 'get_users_following_artists' )

    def extract_albums( self ):
        return self.extract( 'get_users_saved_albums' )

    def extract_tracks( self ):
        return self.extract( 'get_users_saved_tracks' )

    def extract_recently_played( self, last_played_at : str = None ):
        return self.extract( 'get_recently_played', time_str = last_played_at, before = False )

    def extract_playlist_list( self ):
        playlist_list =  self.extract( 'get_user_playlist' )
        ids = playlist_list['id'].unique().tolist()
        return playlist_list, ids

    def extract_playlist_items( self, ids : list ):
        if not ids:
            return ()
        
        playlist_items = {}
        for users, access_token in self.runner.tokens.items():
            for x in ids:
                try:
                    res = SpotifyUtility(access_token).\
                        get_user_playlist_items( playlist_id = x )
                    res[ 'client_unique_id' ]  = users
        
                except Exception as e:
                    print( e )
                    res = {}

            playlist_items[ x ] = res

        return playlist_items 

class Transform():
    def __init__( self ):
        pass

    def clean_get_users_top_items_artists( df : pd.DataFrame ):
        if df.empty:
            return df

        if 'images' in df.columns:
            df = df.drop( columns= 'images' )
            
        df.columns = df.columns.str.lower().str.replace(".", "_").str.strip()
        
        return df

    def clean_get_users_top_items_tracks( df : pd.DataFrame ):
        if df.empty:
            return df

        for alf, bet, chr in zip( 
            [ 'album_artists_name', 'album_artists_id', 'artists_name', 'artists_id' ], 
            [ 'album.artists', 'album.artists', 'artists', 'artists' ], 
            [ 'name', 'id', 'name', 'id' ]  ):
        
            df[ alf ] = df[ bet ].apply( lambda x : [  
                y.get( chr ) if isinstance( y, dict) and y is not None else y for y in x ] 
                    if isinstance(x, list ) and x is not None else x )

        required = {'album.images', 'album.artists', 'artists'}
        if required.issubset(df.columns):
            df = df.drop( columns= [ 'album.images', 'album.artists', 'artists' ] )

        df.columns = df.columns.str.lower().str.replace(".", "_").str.strip()
        
        return df

    def clean_get_user_following_artists( df : pd.DataFrame ):
        if df.empty:
            return df

        df = df.drop( columns= [ 'images' ]  )

        df.columns = df.columns.str.lower().str.replace(".", "_").str.strip()
        return df 

    def clean_get_user_saved_albums( df : pd.DataFrame ):
        if df.empty:
            return df
        
        col = 'album.tracks.items'
        if col in df.columns:

            all_row_df = []
            for r, idx in zip( df[col], df['album.id']):
                if r is not None and not isinstance( r, float ):
                    row_df = pd.json_normalize( r )
                else:
                    row_df = pd.DataFrame()
                
                row_df[ 'album.id'] = idx
                all_row_df.append( row_df )

            rows = pd.concat( all_row_df )

            df = pd.merge( left = rows, right = df, how = 'left', on = 'album.id' )
            
            try:
                for alfa, bete, chr in zip( 
                    [ 'artists_name', 'artists_id', 'album_artists_name', 'album_artists_id'], 
                    [ 'artists', 'artists', 'album.artists', 'album.artists' ], 
                    [  'name', 'id', 'name', 'id'  ] ):
                    df[ alfa ] = df[ bete].apply( lambda x : [ y.get( chr ) if y is not None and isinstance( y, dict ) else y for y in x ]
                                                            if isinstance( x, list ) and x is not None else x  )            
            
                df['album_copyrights'] = df['album.copyrights'].apply( lambda x: 
                                                                    [  y.get( 'text' ) if y is not None and isinstance( y, dict ) else y for y in x ] if isinstance( x, list ) and x is not None  else x
                                                                    ) 

                df['album_copyrights'] = df['album_copyrights'].apply( lambda x : x[0] if x is not None and isinstance( x, list) else x )
                
                df = df.drop( columns= [ 'album.images', 'album.artists', 'artists', 'album.copyrights', 'album.tracks.items' ] )
            except Exception as e:
                            print( e )
                            pass
        
        df.columns = df.columns.str.lower().str.replace(".", "_").str.strip() 
        return df

    def clean_get_user_saved_tracks( df : pd.DataFrame ):
        if df.empty:
            return df

        for col_name, val in zip( [ 'album_artist', 'track_artists' ], [ 'track.album.artists', 'track.artists' ]  ): 
            df[ col_name ] = df[ val ].apply( lambda x : [  
                y.get( 'name' ) if isinstance( y, dict) and y is not None else y for y in x ] 
                    if isinstance(x, list ) and x is not None else x )

        df = df.drop( columns= ( [ 'track.album.artists', 'track.artists' ] + [ 'track.album.images' ]  ) )
        df.columns = df.columns.str.lower().str.replace(".", "_").str.strip()

        return df

    def clean_get_recently_played( df : pd.DataFrame ) -> pd.DataFrame:
        if df.empty:
            return pd.DataFrame()

        #try:
        #    for col in [ 'track.album.artists', 'track.artists'  ]:
        #        df[col] = df[col].apply( lambda x : x[0] if x is not None and not isinstance( x, float) else x )
        #except Exception as e:
        #    print( f"error at normalizing dictionary columns : {e}" )
        #    print( 'retrun : input df' )
        #    return df

        try:
            for x, y, z in zip( 
                    [ 'album_artist', 'album_artist_id', 'artist', 'artist_id' ] ,  
                    [ 'track.album.artists', 'track.album.artists', 'track.artists', 'track.artists' ],
                    [ 'name', 'id', 'name', 'id' ] 
                ):
                #df[x] = df[y].apply( lambda x: x.get( z ) if isinstance( x, dict ) and x is not None else x )
                df[x] = df[y].apply( lambda beta: [ alpha.get( z ) if isinstance( alpha, dict ) and alpha is not None else alpha  for alpha in beta] 
                                       if isinstance( beta, list ) and beta is not None else beta ) 
        except Exception as e:
            print( f'error retrieving value from dictonary columms : [Error]  {e}' )
            return df

        df = df.drop(  columns= [ 'track.album.images', 'track.album.artists', 'track.artists'  ] )
        df.columns = df.columns.str.lower().str.replace(".", "_").str.strip()

        return df    

    def clean_get_user_playlist( df : pd.DataFrame ) -> pd.DataFrame:
        if df.empty:
            return pd.DataFrame()

        try:
            df.drop( columns= 'images' )
        except Exception as e:
            print( e )
            return df

        df.columns = df.columns.str.lower().str.replace(".", "_").str.strip()

        return df

    def clean_get_user_playlist_items( data : dict ) -> pd.DataFrame:
        all_df = []
        for key, items in data.items():
            df = pd.json_normalize( items )
            

            df['working_palylist_id'] = str( key )

            all_df.append( df )

            if all_df is None or not all_df:
                return pd.DataFrame()

        dy = pd.concat( all_df )
        dy : pd.DataFrame
            
        col = [ 'item.album.artists', 'item.artists' ]
        key = [ 'album_artists',  'artists' ]
        for c, k in zip( col, key):
            if c in dy.columns:
                name = f'{k}_name'
                dy[ name ] = dy[ c ].apply( lambda x : 
                                                 
                    [ (y.get( 'name' ) if isinstance( y, dict) and y is not None else y )  for y in x ]
                     if isinstance( x, list ) and x is not None else x
                    )

                id = f'{k}_id'
                dy[ id ] = dy[ c ].apply( lambda x : 
                                                 
                    [ (y.get( 'id' ) if isinstance( y, dict) and y is not None else y )  for y in x ]
                     if isinstance( x, list ) and x is not None else x
                    )

        try:
            dy = dy.drop( columns = ( col + ['item.album.images'] ) )
        except Exception as e:
            print( e )
            return dy        

        dy.columns = dy.columns.str.lower().str.replace(".", "_").str.strip()

        return dy

class Load():
    def __init__( self, runner ):
        self.runner = runner or Runner()

    def load_to_mysql(self, df : pd.DataFrame, name : str ):
        load_results = {}
        
        if df is None:
            load_results[ name ] = "NoneType df"
            return load_results
        
        if df.empty:
            load_results[ name ] = "empty df"
            return load_results

        try:
            self.runner.mysql.load_df_to_table( df, name, if_exists='append' )
            load_results[ name ] = f'successfully uploaded : [ {len(df)} ] rows to {name}'
        except Exception as e:
            init_str =  f'error truncate table to existing table : {str(e)}'
            new_name = f"{name}_fail_{int( time.time() )}"

            for c in df.columns:
                df[ c ] = df[c].astype( str )           

            try:
                self.runner.mysql.load_df_to_table( df, new_name, if_exists='replace' )
                load_results[ name ] = f'{init_str} --> Success-On-Retry : [ {len(df)} ] rows to { new_name}'
            except Exception as e:
                load_results[ name ] = f"{init_str} ----> Error for { new_name } : {e}"    

        return load_results

class PostETL():
    def __init__(self, local = False):
        if local:
            engine = MysqlClient().retry_engine( user_package='izzo', database='raw' )
        if not local:
            engine = MysqlClient().engine( user_package='izzo', database='raw' )
    
        self.mysql = MySQL( engine )

        self.bigquery = BigQuery( client = GcpClient().bq_client(), 
                                  project_id = GcpClient().project_id, 
                                  credits = GcpClient().get_credits() ) 
                
        self.gemini = GenAI( client = GcpClient().genai_client() )

    def get_working_query( self ):
        end_date = pd.Timestamp.now()
        start_date = end_date - pd.Timedelta( days=1)

        start_date = start_date.strftime( '%Y-%m-%d' )
        end_date = end_date.strftime( '%Y-%m-%d' )

        playlist = [ 'playlist_item', 'recently_played', 'top_artist',  'top_tracks', 'saved_tracks', 'saved_albums', 'following' ]
        queries = {}
        for x in playlist:
            with open( 'sql/spotify/from_mysql.sql', 'r' ) as f:
                strsql =  f.read()

                try:
                    substr = \
                        strsql.split( f'# @{x}' )[1].\
                        split( f'# @end_of_{x}' )[0]
                    
                    substr = substr.replace( '@start_date', start_date  ).\
                        replace( '@end_date', end_date)
                except Exception as e:
                    substr = ""
                    continue 

            queries[ x ] = substr

        return queries
    
    def from_mysql_tq_bq( self, query : str, table_name : str ):
        mysqldf = self.mysql.query_to_df( query )

        new_name = table_name.replace( '_', ' ' ).title().replace( ' ', '' )
        
        self.bigquery.df_to_bq( df = mysqldf, 
                                    dataset='Spotify', 
                                    table= new_name,
                                    new=True, 
                                    list_exists= [ 
                                        'artist', 'artist_id', 
                                        'artists', 'artists_id',
                                        'artists_name', 'artist_name',
                                        'album_artist', 'album_artist_id' 
                                        'album_artists', 'album_artists_id' ] )

    def trigger_procedure( self ):
        trigger_results = {}
        query = 'call Spotify.model();'
        try:
            job = self.bigquery.client.query( query )
            job.result()
            trigger_results[ query ] = f" success : { job.job_id } "
            trigger_results[ 'code' ] = 1
        except Exception as e:
            trigger_results[ 'error' ] = f"Error : { str(e) }"
            trigger_results[ 'code' ] = 0
        
        return trigger_results       

    def get_model_trainer( self ):
        trigger_results = {}

        query = "select * from Spotify.GeminiSongData;"
        try:
            dy = self.bigquery.query_to_dataframe( query = query )
            info = f'successfully execueted [ len(df) = { len(dy) } ]'
        except Exception as e:
            raise TypeError( f'Error: {str(e)}' ) 
         
        trigger_results[ query ] = info

        query = """
        select 
            concat(  song_title, "by", artist ) as prev_suggestion 
        from Spotify.WeeklySuggestion;
        """
        try:
            dz = self.bigquery.query_to_dataframe( query = query )
            dz = dz['prev_suggestion'].tolist()
            info = f'successfully execueted [ len(df) = { len(dz) } ]'
        except Exception as e:
            dz = []
            info = f'{str( e )} [ len(df) = { len(dz) } ]'

        trigger_results[ query ] = info

        return dy, dz, trigger_results 

    def generate_suggested_song( self, df : pd.DataFrame, dz : list ):
        prompt = f"""
            song_metrics = {json.dumps(df.to_dict(orient="records"), separators=(",", ":"), default=str)}

            Generate a json-structured response of song suggestion:
            1. Suggests new 6 songs for each playlist.
            2. Use metrics such as weekly rank and minutes and so on ; to create algorithm and support your suggestions.
                Example:namely top 1 song for playlist X is Y song, by Z artists. to suggest a new song for users: 
                        we can find more underrated song of artist  Z, or any other song similar vibe like Y, 
                        or any song from artists related to artist Z
            3. suggested song cannot be a song that already available in playlist (song_metrics data) .
            """\
            .strip()

        if dz:
            prompt = prompt + f"while predicted song cannot be in this list { dz }."

        response = self.gemini.generate_content( prompt=prompt, return_df= SuggestedSong )
        data, usage = self.gemini.mime_response( response = response, text = False)
        model  = pd.DataFrame( data )

        return model, usage

    def upload_gemini_product_to_bq( self , df ):
        upload_status = {}
        try:
            self.bigquery.df_to_bq( 
                df = df, dataset="Spotify", table = "WeeklySuggestion", new = False  )
            upload_status[ 'upload_status' ] = f"uploaded {len(df)} to WeeklySuggestion"
        except:
            try:
                self.bigquery.df_to_bq( 
                                df = df, dataset="Spotify", table = "WeeklySuggestion_failappend", new = False  )
                upload_status[ 'upload_status' ] = f"uploaded {len(df)} to WeeklySuggestion"
            except Exception as e:
                raise TypeError( f'Error: {str(e)}' )
            

        

    
