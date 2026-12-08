import pandas as pd
from collections.abc import Callable
from datetime import datetime, timedelta
from airflow.decorators import dag, task

from pipelines.spotifypipeline import PostETL 

DEFAULT_ARGS = {
    "owner": "data-eng",
    "retries": 0,
    "retry_delay": timedelta(minutes=2)
}

@dag(
    dag_id="Spotify-PostJobs",
    default_args=DEFAULT_ARGS,
    start_date=datetime(2026, 1, 1),
    schedule="0 9 * * 6,1,4",
    catchup=False,
    max_active_runs=1, 
    tags = [ 'Establish Runner', 'Get Query(ies)', 'Checkout Query', 'Perform PostETL Jobs']
)
def spotify_pipeline():
    @task
    def est_runner() -> str:
        try:
            runner = PostETL()

            try:
                dx = runner.bigquery.query_to_dataframe( 'select 1' ).iat[0, 0]
                dy = runner.mysql.query_to_df( 'select 1' ).iat[0, 0]
            except:
                dx = 0
                dy = 0

            code = dx * dy
            
            if code == 1:
                return 'runner-established' 
        except Exception as e:
            return f"{str(e)}"
        
    @task
    def get_query_list( runner_status ):    
        if runner_status != 'runner-established':
            raise ValueError( 'Runner is Not Healthy' )
        
        runner = PostETL()
        return runner.get_working_query()

    @task
    def checkout_query( query_list : dict ):
        if not query_list:
            raise ValueError( f'missing query_list [ all ]'  ) 
        
        for x, q in query_list.items():
            if q == "" or q is None:
                raise ValueError( f'missing query [ {x} ]'  )

        return 1

    @task
    def from_mysql_to_bq( query_list : dict, approval_code : int ):
        if approval_code != 1:
            raise ValueError( f'fail to proceed job, approval_code != 1' )
        
        runner = PostETL()

        job_status = {}
        for x, q in query_list.items():
            try:
                runner.from_mysql_tq_bq( q, x )
                job_status[ x ] = f'successfully load {x} to BigQuery'
            except Exception as e:
                job_status[ x ] = f'Fail load {x} to BigQuery : [ {str(e)} ]'

        return job_status
    
    runner_status = est_runner()

    query_list = get_query_list( runner_status=runner_status )

    code = checkout_query( query_list= query_list )

    from_mysql_to_bq( query_list=query_list, approval_code = code ) 

dag = spotify_pipeline()
