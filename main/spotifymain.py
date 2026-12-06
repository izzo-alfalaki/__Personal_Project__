########## TEST SPOTIFY MAIN
from pipelines.spotifypipeline import Runner, Extract, Transform, Load 
import pandas as pd

def spotify_pipeline():
    def est_runner() -> str:
        try:
            _ = Runner( local=True)
            status = 'None stats for ClientBuild' 
        except Exception as e:
            status = f"runner-established [ Exception ] : { str(e) }"
        
        return status

    def get_latest_playtime() -> str:
        runner = Runner( local=True)
        query = """
                select 
                    played_at 
                from recently_played 
                order by 
                    cast( left( 
                    replace( upper(played_at) , "T", " " )
                    , 19) as datetime ) desc 
                limit 1
                """    

        try:
            last_playtime = runner.mysql.query_to_df( query = query )
        except Exception as e:
            print( e )
            last_playtime = pd.DataFrame() 
        
        if last_playtime.empty or last_playtime["played_at"].iloc[0] is None:
            return "last_playtime is None"

        last_playtime = str(last_playtime["played_at"].iloc[0])
        return f"last_playtime fetched;-{last_playtime}"

    def perform_etl( runner_status : str, last_playtime_status : str ) ->  str :
        runner = Runner( local=True)

        try:
            last_playtime = last_playtime_status.split( ';-' )[1].strip()
        except Exception as e:
            last_playtime = None

        fetch = Extract( runner )
        df = fetch.extract_recently_played( last_played_at = last_playtime )

        fetch_status = f"fetched across [ extract_recently_played ] : len(df) = {len( df )}"

        try:
            df = Transform.clean_get_recently_played( df = df )
            transform_status = f"Complete Transform Stage : len(df) = [{len( df )}]"
        except Exception as e:
            df = None
            transform_status = f"Error at Transform Stage : [{str(e)}]" 
    
        load = Load( runner )
        load_status = load.load_to_mysql( df=df, name = 'recently_played' )
        
        return f" {runner_status} --> {last_playtime_status} --> \
            {fetch_status} --> {transform_status} --> {load_status}"

    runner_status = est_runner()
    playtime_status = get_latest_playtime()
    dag = perform_etl( runner_status, playtime_status )

    return dag

#########################################################################
#########################################################################
#########################################################################
#########################################################################


def spotify_pipeline():
    def est_runner() -> str:
        try:
            _ = Runner( local=True )
            status = 'None stats for ClientBuild' 
        except Exception as e:
            status = f"runner-established [ Exception ] : {str(e)}"
        
        return status

    def etl_list_of_playlist( runner_status ) -> dict:
        runner = Runner( local=True )
        
        exctract_status = {}
        extract = Extract( runner )

        try:
            playlist_list, ids = extract.extract_playlist_list()
        except Exception as e:
            exctract_status[ 'Exception_Catch' ] =  f"[Error] at Extract Stage : {e}" 
            ids = []
            playlist_list = pd.DataFrame()

        exctract_status[ 'list_obtained' ] = ids 
        exctract_status[ 'PlayList len(df)'] = len(playlist_list)
        
        if 'id' in playlist_list.columns and 'snapshot_id' in playlist_list.columns:
           exctract_status[ 'SnapshotCheck'] = playlist_list[[ 'id', 'snapshot_id' ]]
        else:
           exctract_status[ 'SnapshotCheck'] = pd.DataFrame()

        transform_status = {}
        try:
            df = Transform.clean_get_user_playlist( df = playlist_list)
        except Exception as e:
            transform_status[ 'Exception_Transform' ] = str(e)  
            df = pd.DataFrame()  
        
        
        if len(df) != len(playlist_list):
            transform_status[ 'Transform Stauts' ] = f"dataframe-deprecated : {len( playlist_list )} -> {len(df)}"
        else:    
            transform_status[ 'Transform Stauts' ] = f"clean df : {len( df )}"

        load = Load( runner )
        load_status = load.load_to_mysql( df, 'playlist_list' )

        return {
            "Establish_Status" :  runner_status,
            "Extract_Status" : exctract_status,
            "Transform_Status" : transform_status,
            "Load_Status" : load_status
        }

    def playlist_items_etl_approval( runner_status, list_result : dict ):
        runner = Runner( local=True )

        approval_result = {}
        approval_result['Runner Result:'] = runner_status
        if list_result.get( "Extract_Status" ).get( 'SnapshotCheck').empty:
            approval_result[ 'Results' ] = f"No DataFrame Accessed"
            return approval_result
            
        dx = list_result.get( "Extract_Status" ).get( 'SnapshotCheck')

        try:
            df = runner.mysql.query_to_df( """ 
                    with a as(
                        select 
                            id as old_id, snapshot_id, 
                            row_number() over ( PARTITION BY id order by 
                                            cast(unique_timestamp as DATETIME) desc  ) 
                            as rn
                        from playlist_list 
                    )
                    
                    select old_id, snapshot_id from a where rn = 2 ;
                                        """  )

        except Exception as e:
            approval_result[ 'Snapshot from mysq Error'] = str(e)
            return approval_result
            
        if not df.empty:
            check = pd.merge( dx, df, how='left', on = 'snapshot_id') 
            mask = check[ 'old_id' ].isna()
            check = check.loc[mask]
            check = check['id'].tolist()

            approval_result[ 'Required Refresh for'] = check
            return approval_result         

    def etl_playlist_items( runner_status, approval_result  ) : #-> str:
        ids = approval_result.get( 'Required Refresh for' )
        if not ids:
            return {
                "Immediate Break" : f"Approval Results : {approval_result}"
            }

        runner = Runner( local=True )
        
        extract_status = {}
        extract = Extract( runner=runner)
        data = extract.extract_playlist_items( ids = ids )
        
        extract_status[ 'Extracted from Plylist'] = len( data )

        transform_status = {}
        try:
            df = Transform.clean_get_user_playlist_items( data = data)
            transform_status[ 'Transform Stauts' ] = f"clean df : {len( df )}"
        except Exception as e:
            transform_status[ 'Exception_Transform' ] = str(e)  
            df = pd.DataFrame()  

        load = Load( runner )
        load_status = load.load_to_mysql( df, 'playlist_items' )       

        return {
            "Filtered-List" : approval_result,
            
            "PlaylistItems" : {
                "Establish_Status" :  runner_status,
                "Extract_Status" : extract_status,
                "Transform_Status" : transform_status,
                "Load_Status" : load_status
                }
        }

    runner_status = est_runner()
    playlist_status = etl_list_of_playlist( runner_status=runner_status)
    filtered_list = playlist_items_etl_approval( runner_status, list_result = playlist_status ) 
    return etl_playlist_items( runner_status=runner_status, approval_result= filtered_list )

#########################################################################
#########################################################################
#########################################################################
#########################################################################

from collections.abc import Callable
from pipelines.spotifypipeline import Runner, Extract, Transform, Load 

def wrapper(runner, 
            extract_method: str,
            transform_fn: Callable[[pd.DataFrame], pd.DataFrame],
            table_name: str 
            ) -> dict:
    
    job_status: dict = {}

    extract = Extract(runner=runner)
    extract_fx = getattr(extract, extract_method, None)
    if not callable(extract_fx):
        job_status["Extract-Stage"] =\
        f"Exception [ 'Extract' has no callable '{extract_method}' ] - Immediate-Break" 
        return job_status

    try:
        df = extract_fx()
        job_status["Extract-Stage"] =\
            f"df: {len(df) if df is not None else 0}, Exception [None]"
    except Exception as e:
        job_status["Extract-Stage"] =\
            f"df: 0, Exception [ {str(e)} ] ; Immediate-Break"
        
        return job_status

    df : pd.DataFrame
    
    if df is None or df.empty:
        job_status["Break"] = "df: 0, Exception [ Null Dataframe ] ; Immediate-Break" 
        return job_status

    try:
        clean_df = transform_fn(df)
    except Exception as e:
        job_status["Transform-Stage"] = f"df: 0, Exception [ {str(e)} ] ; Immediate-Break"
        return job_status

    raw_len = len(df)
    clean_len = len(clean_df) if clean_df is not None else 0
    job_status["Transform-Stage"] = f"df: {clean_len}, Exception [None]"

    if raw_len != clean_len:
        job_status["Transform-Stage"] = f"Mismatch ; [ df({raw_len} rows) != clean_df({clean_len} rows) ]"
        
    if clean_df is None or clean_df.empty:
        job_status["Break"] = "df: 0, Exception [ Empty Cleaned Dataframe ] ; Immediate-Break"
        return job_status

    try:
        load = Load(runner=runner)
        load_status = load.load_to_mysql(clean_df, table_name)
        job_status["Load-Stage"] = load_status
    except Exception as e:
        job_status["Load-Stage"] = f"Exception [ {str(e)} ]"
        return job_status

    job_status["code"] = 1
    return job_status

def spotify_pipeline():
    def est_runner() -> str:
        try:
            _ = Runner( local=True )
            return 'runner-established' 
        except Exception as e:
            raise ValueError( str( e ) )
        
    def etl_top_artists( runner_status ):    
        job_status = {}
                
        runner = Runner( local=True )
        job_status = wrapper(runner = runner, 
                extract_method= 'extract_top_artist', 
                transform_fn= Transform.clean_get_users_top_items_artists,
                table_name='user_top_artists' )

        if job_status.get( 'code' ) != 1:
            raise KeyError( 'Proceed Code [1] not found; break_immediatelly' )

        return {'Runner-Status' : runner_status,
                'Job-Status' : job_status }  

    def etl_top_tracks( runner_status, prev_job : dict ):
        
        runner = Runner( local=True )
        job_status = wrapper(runner = runner, 
                extract_method= 'extract_top_tracks', 
                transform_fn= Transform.clean_get_users_top_items_tracks,
                table_name='users_top_tracks' )
        
        if job_status.get( 'code' ) != 1:
            raise KeyError( 'Proceed Code [1] not found; break_immediatelly' )        
        
        return {'Runner-Status' : runner_status,
                'Previous-Job Code' : prev_job.get( 'code' ),
                'Job-Status' : job_status }
            
    def etl_users_saved_albums( runner_status, prev_job : dict ):
        
        runner = Runner( local=True )
        job_status = wrapper(runner = runner, 
                extract_method= 'extract_albums', 
                transform_fn= Transform.clean_get_user_saved_albums,
                table_name='users_saved_albums' )
        
        if job_status.get( 'code' ) != 1:
            raise KeyError( 'Proceed Code [1] not found; break_immediatelly' )        
        
        return {'Runner-Status' : runner_status,
                'Previous-Job Code' : prev_job.get( 'code' ),
                'Job-Status' : job_status }        

    def etl_users_saved_tracks( runner_status,  prev_job : dict ):
        
        runner = Runner( local=True )
        job_status = wrapper(runner = runner, 
                extract_method= 'extract_tracks', 
                transform_fn= Transform.clean_get_user_saved_tracks,
                table_name='users_saved_tracks' )
        
        if job_status.get( 'code' ) != 1:
            raise KeyError( 'Proceed Code [1] not found; break_immediatelly' )        
        
        return {'Runner-Status' : runner_status,
                'Previous-Job Code' : prev_job.get( 'code' ),
                'Job-Status' : job_status }
    
    def etl_users_following( runner_status, prev_job : dict):
        
        runner = Runner( local=True )
        job_status = wrapper(runner = runner, 
                extract_method= 'extract_following', 
                transform_fn= Transform.clean_get_user_following_artists,
                table_name='users_following' )

        if job_status.get( 'code' ) != 1:
            raise KeyError( 'Proceed Code [1] not found; break_immediatelly' )        
        
        return {'Runner-Status' : runner_status,
                'Previous-Job Code' : prev_job.get( 'code' ),
                'Job-Status' : job_status }

    def job_compile( top_artists : dict, top_tracks : dict, following : dict, saved_albums : dict, saved_tracks : dict ):
        
        job_not_loaded_to_mysql = {}
        for y,  x in\
            zip([ 'top_artists', 'top_tracks', 'following', 'saved_albums', 'saved_tracks'], 
                [ top_artists, top_tracks, following, saved_albums, saved_tracks ]):
            if x.get( 'Job-Status' ).get('code') != 1:
                job_not_loaded_to_mysql[ y ] = x

        return job_not_loaded_to_mysql

    runner_status = est_runner()

    top_artists = etl_top_artists( runner_status)
    top_tracks = etl_top_tracks( runner_status, top_artists )
    
    saved_albums = etl_users_saved_albums( runner_status, top_tracks )
    saved_tracks = etl_users_saved_tracks( runner_status, saved_albums )
    
    following = etl_users_following( runner_status, saved_tracks )

    return job_compile( top_artists , top_tracks , following , saved_albums , saved_tracks  )

dag = spotify_pipeline()
print( dag )