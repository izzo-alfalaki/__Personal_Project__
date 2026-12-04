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
    dag_id="Spotify-ETLPipelines",
    default_args=DEFAULT_ARGS,
    start_date=datetime(2026, 1, 1),
    schedule="30 6 * * *",
    catchup=False,
    max_active_runs=1,
    tags = [ 'Establish Runner', 'Get Variables', 'Perform ETL Pipelines']
)
def spotify_pipeline():
    @task
    def est_runner() -> tuple[object, str]:
        try:
            runner = Runner()
            status = 'None stats for ClientBuild' 
        except Exception as e:
            runner = None
            status = f"runner-established [ Exception ] : {e}"
        
        return runner, status

    @task
    def get_latest_playtime( runner ) -> tuple[str, str]:
        if runner is None:
            raise TypeError( 'runner is NoneType' ) 
         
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

        try:
            last_playtime = runner.mysql.query_to_df( query = query ) 
        except Exception as e:
            print( e )
            return None
        
        if not last_playtime.empty:
            last_playtime = last_playtime["played_at"].iloc[0]
        else:
            return None

        if last_playtime is not None:
            status = f" last_playtime fetched at : [{last_playtime}] "
        else:
            status = f" last_playtime is NoneType : [{last_playtime}] "
        return last_playtime, status

    @task
    def perform_etl( runner, runner_status, last_playtime_status, last_playtime : str | None ) -> tuple[ pd.DataFrame, str ]:
        fetch = Extract( runner )
        df = fetch.extract_recently_played( last_played_at= last_playtime )

        fetch_status = f"fetched across [ extract_recently_played ] : len(df) = {len( df )}"

        if df.empty:
            return pd.DataFrame(), f" Null Dataframe passed to Transform Stage "

        try:
            df = Transform().clean_get_recently_played( df = df )
            transform_status = f"Complete Transform Stage : len(df) = [{len( df )}]"
        except Exception as e:
            df = None
            transform_status = f"Error at Transform Stage : [{e}]" 
    
        load = Load( runner )
        load_status = load.load_to_mysql( df=df, name = 'recently_played' )
        
        return f" {runner_status} --> {last_playtime_status} --> \
            {fetch_status} --> {transform_status} --> {load_status}"

    runner, runner_status = est_runner()
    latest_playtime, playtime_status = get_latest_playtime( runner=runner )

    perform_etl( runner , runner_status, playtime_status, last_playtime= latest_playtime )

dag = spotify_pipeline()

    



