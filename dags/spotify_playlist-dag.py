import pandas as pd
from datetime import datetime, timedelta
from airflow.decorators import dag, task

from pipelines.spotifypipeline import Runner, Extract, Transform, Load 

DEFAULT_ARGS = {
    "owner": "data-eng",
    "retries": 0,
    "retry_delay": timedelta(minutes=2)
}

@dag(
    dag_id="Spotify-ETLPlaylist",
    default_args=DEFAULT_ARGS,
    start_date=datetime(2026, 1, 1),
    schedule="0 */12 * * *",
    catchup=False,
    max_active_runs=1,
    tags = [ 'Establish Runner', 'ETL List of Playlist', 'Filter ETL List of Playlist' , 'ETL Playlist Items']
)
def spotify_pipeline():
    @task
    def est_runner() -> str:
        try:
            _ = Runner()
            status = 'None stats for ClientBuild' 
        except Exception as e:
            status = f"runner-established [ Exception ] : {str(e)}"
        
        return status

    @task
    def etl_list_of_playlist( runner_status ) -> dict:
        runner = Runner()
        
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

    @task
    def playlist_items_etl_approval( runner_status, list_result : dict ):
        runner = Runner()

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

    @task
    def etl_playlist_items( runner_status, approval_result  ) : #-> str:
        
        try:
            ids : pd.DataFrame

            ids = approval_result.get( "Extract_Status" ).get( 'SnapshotCheck')
            ids = ids['id'].tolist()

        except Exception as e:
            ids = approval_result.get( 'Required Refresh for' )
            if not ids:
                return {
                    "Immediate Break" : f"Approval Results : {approval_result}"
                }

        runner = Runner()
        
        extract_status = {}
        extract = Extract( runner=runner)
        data = extract.extract_playlist_items( ids = ids )
        
        extract_status[ 'Extracted from Plylist'] = len( data )

        transform_status = {}
        try:
            df = Transform.clean_get_user_playlist_items( data = data )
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
    etl_playlist_items( runner_status=runner_status, approval_result = filtered_list )

dag = spotify_pipeline()