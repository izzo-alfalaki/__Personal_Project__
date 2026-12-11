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
                job_status[ 'code' ] = 1
            except Exception as e:
                raise TypeError( f'Error: {str(e)}' )

        return job_status

    @task
    def trigger_uploaded_df( job_status ):
        
        runner = PostETL()
        trigger_result = runner.trigger_procedure()

        if trigger_result.get('code') == 0:
            raise TypeError(  f"{trigger_result.get( 'error' ) }" )

        return {"previous job code" : f"{job_status.get('code')}", 
                "trigger_results" : trigger_result }

    @task
    def get_suggestions_model( job_status ):
        runner = PostETL()
        dy, dz, trainer_result = runner.get_model_trainer()
        model, usage = runner.generate_suggested_song( df = dy, dz = dz )
        upload_result = runner.upload_gemini_product_to_bq( df = model ) 

        return {"previous_job" : job_status,
                "get model-trainer stage" : trainer_result,
                "gemini stage" : usage,
                "upload- stage" : upload_result
                }
    
    runner_status = est_runner()

    query_list = get_query_list( runner_status=runner_status )

    code = checkout_query( query_list= query_list )

    job_status = from_mysql_to_bq( query_list=query_list, approval_code = code ) 

    trigger_status = trigger_uploaded_df(job_status=job_status )

    get_suggestions_model( job_status = trigger_status )

dag = spotify_pipeline()
