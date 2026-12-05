"""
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
"""

import pandas as pd
from collections.abc import Callable
from datetime import datetime, timedelta
from airflow.decorators import dag, task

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

DEFAULT_ARGS = {
    "owner": "data-eng",
    "retries": 0,
    "retry_delay": timedelta(minutes=2)
}

@dag(
    dag_id="Spotify-ETLUsersInfo",
    default_args=DEFAULT_ARGS,
    start_date=datetime(2026, 1, 1),
    schedule="0 9 * * 6,1,4",
    catchup=False,
    max_active_runs=1 #, tags = [ 'Establish Runner', 'Get Variables', 'Perform ETL Pipeline']
)
def spotify_pipeline():
    @task
    def est_runner() -> str:
        try:
            _ = Runner()
            return 'runner-established' 
        except Exception as e:
            raise ValueError( str( e ) )
        
    @task
    def etl_top_artists( runner_status ):    
        job_status = {}
                
        runner = Runner()
        job_status = wrapper(runner = runner, 
                extract_method= 'extract_top_artist', 
                transform_fn= Transform.clean_get_users_top_items_artists,
                table_name='user_top_artists' )

        if job_status.get( 'code' ) != 1:
            raise KeyError( 'Proceed Code [1] not found; break_immediatelly' )

        return {'Runner-Status' : runner_status,
                'Job-Status' : job_status }  

    @task
    def etl_top_tracks( runner_status, prev_job : dict ):
        
        runner = Runner()
        job_status = wrapper(runner = runner, 
                extract_method= 'extract_top_tracks', 
                transform_fn= Transform.clean_get_users_top_items_tracks,
                table_name='users_top_tracks' )
        
        if job_status.get( 'code' ) != 1:
            raise KeyError( 'Proceed Code [1] not found; break_immediatelly' )        
        
        return {'Runner-Status' : runner_status,
                'Previous-Job Code' : prev_job.get( 'code' ),
                'Job-Status' : job_status }
            
    @task
    def etl_users_saved_albums( runner_status, prev_job : dict ):
        
        runner = Runner()
        job_status = wrapper(runner = runner, 
                extract_method= 'extract_albums', 
                transform_fn= Transform.clean_get_user_saved_albums,
                table_name='users_saved_albums' )
        
        if job_status.get( 'code' ) != 1:
            raise KeyError( 'Proceed Code [1] not found; break_immediatelly' )        
        
        return {'Runner-Status' : runner_status,
                'Previous-Job Code' : prev_job.get( 'code' ),
                'Job-Status' : job_status }        

    @task
    def etl_users_saved_tracks( runner_status,  prev_job : dict ):
        
        runner = Runner()
        job_status = wrapper(runner = runner, 
                extract_method= 'extract_tracks', 
                transform_fn= Transform.clean_get_user_saved_tracks,
                table_name='users_saved_tracks' )
        
        if job_status.get( 'code' ) != 1:
            raise KeyError( 'Proceed Code [1] not found; break_immediatelly' )        
        
        return {'Runner-Status' : runner_status,
                'Previous-Job Code' : prev_job.get( 'code' ),
                'Job-Status' : job_status }
    
    @task
    def etl_users_following( runner_status, prev_job : dict):
        
        runner = Runner()
        job_status = wrapper(runner = runner, 
                extract_method= 'extract_following', 
                transform_fn= Transform.clean_get_user_following_artists,
                table_name='users_following' )

        if job_status.get( 'code' ) != 1:
            raise KeyError( 'Proceed Code [1] not found; break_immediatelly' )        
        
        return {'Runner-Status' : runner_status,
                'Previous-Job Code' : prev_job.get( 'code' ),
                'Job-Status' : job_status }

    @task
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

    job_not_loaded_to_mysql = job_compile( top_artists , top_tracks , following , saved_albums , saved_tracks  )

dag = spotify_pipeline()
