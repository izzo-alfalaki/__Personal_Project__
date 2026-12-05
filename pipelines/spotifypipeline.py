from common.connection.spotify import SpotifyClient
from common.utility.spotifyutility import SpotifyUtility

from common.utility.mysqlutility import MySQL
from common.connection.mysql import MysqlClient

import pandas as pd
import time

class Runner:
    def __init__(self, local = False):
        if local:
            engine = MysqlClient().retry_engine( user_package='izzo', database='raw' )
        if not local:
            engine = MysqlClient().engine( user_package='izzo', database='raw' )
    
        self.mysql = MySQL( engine )

        spotify_client = SpotifyClient( mysqlclient= self.mysql )
        spotify_access_token = spotify_client.build_client()
        
        self.spotify = SpotifyUtility( access_token= spotify_access_token )

class Extract():
    def __init__(self, runner):
        self.runner = runner or Runner()

    def extract(self, endpoint: str, **kwargs ) -> pd.DataFrame:
        fx = getattr(self.runner.spotify, endpoint, None)
        if not callable(fx):
            raise AttributeError(
                f"'{type(self.runner.spotify).__name__}' has no callable endpoint"
                f" '{endpoint}'" 
                )
        
        try:
            data = fx(**kwargs) if kwargs else fx()
        except Exception as e:
            print(e)
            return pd.DataFrame()

        if not data:
            print("response not convertable to dataframe")
            return pd.DataFrame()

        try:
            return pd.json_normalize(data)
        except Exception as e:
            print(e)
            return pd.DataFrame()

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

        for x in ids:
            try:
                res = self.runner.spotify.get_user_playlist_items( playlist_id = x )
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

        df[ 'album.artists' ] = df[ 'album.artists' ].apply( lambda x : [  
            y.get( 'name' ) if isinstance( y, dict) and y is not None else y for y in x ] 
                if isinstance(x, list ) and x is not None else x )

        if 'album.images' in df.columns and 'album.artists' in df.columns:
            df = df.drop( columns= [ 'album.images', 'album.artists' ] )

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
                if r is not None and isinstance( r, dict ):
                    row_df = pd.json_normalize( r )
                    row_df[ 'album.id'] = idx 


                all_row_df.append( row_df )

            rows = pd.concat( all_row_df )
            rows : pd.DataFrame

            for alfa, bete in zip( [ 'artists_name', 'artists_id'], [  'name', 'id'  ] ):
                rows[ alfa ] = rows[ 'artists' ].apply( lambda x : 
                                                    [ ( y.get( bete ) if y is not None and isinstance( y, dict ) else y ) 
                                                        for y in x   ]
                                                        if isinstance( x, list ) and x is not None else x  )
        
            rows = rows.drop(  columns = 'artists' )
    
            #rows.to_csv( f'{clean_csv}/get_user_saved_albums_rows.csv')
            #df.to_csv( f'{clean_csv}/get_user_saved_albums.csv' )

            # same_col = [ c for c in rows.columns if c in df.columns ]
            #if same_col:
            #    df = pd.merge( left = df, right = rows, how = 'left', on = same_col )

            df = pd.merge( left = rows, right = df, how = 'left', on = 'album.id' )
            df['album_copyrights'] = df['album.copyrights'].apply( lambda x: 
                                                                [  y.get( 'text' ) if y is not None and isinstance( y, dict ) else y for y in x ] if isinstance( x, list ) and x is not None  else x
                                                                ) 

            df['album_copyrights'] = df['album_copyrights'].apply( lambda x : x[0] if x is not None and isinstance( x, list) else x )

            df = df.drop( columns= [ 'album.images', 'album.artists', col, 'album.copyrights' ] )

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

        try:
            for col in [ 'track.album.artists', 'track.artists'  ]:
                df[col] = df[col].apply( lambda x : x[0] if x is not None and x[0] else x )
        except Exception as e:
            print( f"error at normalizing dictionary columns : {e}" )
            print( 'retrun : input df' )
            return df

        try:
            for x, y, z in zip( 
                    [ 'album_artist', 'album_artist_id', 'artist', 'artist_id' ] ,  
                    [ 'track.album.artists', 'track.album.artists', 'track.artists', 'track.artists' ],
                    [ 'name', 'id', 'name', 'id' ] 
                ):
                df[x] = df[y].apply( lambda x: x.get( z ) if isinstance( x, dict ) and x is not None else x )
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