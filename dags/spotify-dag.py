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
    dag_id="Spotify-ETLPipeline",
    default_args=DEFAULT_ARGS,
    start_date=datetime(2026, 1, 1),
    schedule="0 */2 * * *",
    catchup=False,
    max_active_runs=1,
    tags = [ 'Establish Runner', 'Get Variables', 'Perform ETL Pipeline']
)
def spotify_pipeline():
    @task
    def est_runner() -> str:
        try:
            _ = Runner()
            status = 'None stats for ClientBuild' 
        except Exception as e:
            status = f"runner-established [ Exception ] : {e}"
        
        return status

    @task
    def get_latest_playtime() -> str:
        runner = Runner()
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
        
        query = """
                select '2026-12-03T14:53:46.122Z' as played_at 
                """

        last_playtime = runner.mysql.query_to_df( query = query ) 
        
        if last_playtime.empty or last_playtime["played_at"].iloc[0] is None:
            return "last_playtime is None"

        last_playtime = str(last_playtime["played_at"].iloc[0])
        return f"last_playtime fetched;-{last_playtime}"

    @task
    def perform_etl( runner_status : str, last_playtime_status : str ) ->  str :
        runner = Runner()

        last_playtime = last_playtime_status.split( ';-' )[1].strip() 
        fetch = Extract( runner )
        df = fetch.extract_recently_played( last_played_at = last_playtime )

        fetch_status = f"fetched across [ extract_recently_played ] : len(df) = {len( df )}"

        if df.empty:
            return f" {runner_status} --> {last_playtime_status} --> {fetch_status}"

        try:
            df = Transform.clean_get_recently_played( df = df )
            transform_status = f"Complete Transform Stage : len(df) = [{len( df )}]"
        except Exception as e:
            df = None
            transform_status = f"Error at Transform Stage : [{e}]" 
    
        load = Load( runner )
        load_status = load.load_to_mysql( df=df, name = 'recently_played' )
        
        return f" {runner_status} --> {last_playtime_status} --> \
            {fetch_status} --> {transform_status} --> {load_status}"

    runner_status = est_runner()
    playtime_status = get_latest_playtime()
    perform_etl( runner_status, playtime_status )

dag = spotify_pipeline()

    



