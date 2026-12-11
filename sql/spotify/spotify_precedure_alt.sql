create or replace procedure Spotify.altmodel()
begin 

create or replace table Spotify.GeminiArtistDataAlt as

with x as (
  select max( weekly_rank ) as max_rank from `Spotify.PlaylistSumArtist`

)

, alpha as(

  select * replace( 
    case when weekly_rank is null then 
      x.max_rank + 1 else weekly_rank end as weekly_rank, 
      
    case when minutes_spend is null then 
      0 else minutes_spend end as minutes_spend   
      
    ) from `Spotify.PlaylistSumArtist`  cross join x 
)
 select 
  case when alpha.weekly_rank is null then 0 else alpha.weekly_rank end as weekly_rank,
  
  coalesce( alpha.artists_id, beta.artist_id ) artists_id, 
  
  coalesce( alpha.artists_name, beta.artist ) artists_name,
  
  coalesce( alpha.minutes_spend, beta.duration_mins )  minutes_spend,

  sum(unique_song) as unique_song_played,
  
    coalesce( array_agg( alpha.playlist_name ignore nulls ),
              array_agg( beta.playlist_name ignore nulls ) ) playlist_name,
  
   coalesce( array_agg( alpha.playlist_ranking ignore nulls ),
              array_agg( beta.playlist_ranking ignore nulls )  ) playlist_ranking,
  
    coalesce( array_agg( alpha.song_rangking_in_playlist ignore nulls ),
              array_agg( beta.song_rangking_in_playlist ignore nulls ) )  song_rangking_in_playlist,
  
    array_agg( beta.hour_time IGNORE NULLS ) hour_time, 
   array_agg( beta.day_of_week IGNORE NULLS ) day_of_week,
   array_agg( beta.total_played IGNORE NULLS ) total_played  
  
  
  from  alpha full outer join (
    select 
  hour_time, day_of_week, artist_id, artist, playlist_name, 

  sum( count( distinct( song_id) ) ) over ( partition by hour_time, day_of_week, artist_id, artist  ) unique_song, 
  sum( duration_mins ) duration_mins,  
  sum( total_played ) total_played,
  0 as playlist_ranking, 0 as song_rangking_in_playlist

from `Spotify.Activity`
where hour_time is not null and day_of_week is not null
group by hour_time, day_of_week, artist_id, artist, playlist_name  
  )  beta on alpha.artists_id = beta.artist_id 
  
  group by weekly_rank, artists_name, artists_id, minutes_spend  
  order by weekly_rank asc
;

create or replace table Spotify.GeminiSongDataAlt as
--with izz as (

with x as (
  select max( weekly_rank ) as max_rank from `Spotify.PlaylistSumSong`

)

, alpha as(

  select * replace( 
    case when weekly_rank is null then 
      x.max_rank + 1 else weekly_rank end as weekly_rank, 
      
    case when minutes_spend is null then 
      0 else minutes_spend end as minutes_spend   
      
    ) from `Spotify.PlaylistSumSong`  cross join x 
)
 select 
 case when alpha.weekly_rank is null then 0 else alpha.weekly_rank end as weekly_rank, 

  coalesce( alpha.song_id, beta.song_id ) song_id, 
  
  coalesce( alpha.song_name, beta.song_name ) song_name,
  
  coalesce( alpha.song_class_year, cast( beta.class_of_year as int64) ) song_class_year,
  
  coalesce( alpha.minutes_spend, beta.duration_mins )  minutes_spend,
  
  coalesce( array_agg( alpha.playlist_name ignore nulls ),
            array_agg( beta.playlist_name ignore nulls ) ) playlist_name,
  
  coalesce( array_agg( alpha.playlist_ranking ignore nulls ),
            array_agg( beta.playlist_ranking ignore nulls )  ) playlist_ranking,
  
  coalesce( array_agg( alpha.song_rangking_in_playlist ignore nulls ),
            array_agg( beta.song_rangking_in_playlist ignore nulls ) )  song_rangking_in_playlist,
  
  array_agg( beta.hour_time IGNORE NULLS ) hour_time, 
  array_agg( beta.day_of_week IGNORE NULLS ) day_of_week,
  array_agg( beta.total_played IGNORE NULLS ) total_played 
  
  
  from  alpha full outer join (
    select *, 0 as playlist_ranking, 0 as song_rangking_in_playlist from `Spotify.Activity` where hour_time is not null and day_of_week is not null 
  )  beta on alpha.song_id = beta.song_id 
  
  group by weekly_rank, minutes_spend, song_class_year, song_name, song_id 
  order by weekly_rank asc
  
--) select max(weekly_rank) from ( 
--  with a as( select max(weekly_rank) ax from izz ) select * from izz cross join a  where weekly_rank != a.ax  ) 
;

end;