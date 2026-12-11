create or replace procedure Spotify.model()
begin

create or replace table `Spotify.RecentlyPlayed` as 
select * from `Spotify.RecentlyPlayed` where safe_cast( track_type as float64 ) is null ;

#######################################################################

create or replace table Spotify.WeeklySumArtist as 

# who artist is top this week
with a as(
SELECT
  artists, 
  t.artist_id[SAFE_OFFSET(x)] AS artist_id,
  t.song_name AS song_name,
  safe_divide( cast( track_duration_ms as float64 ) , 60000 ) as minutes_spend
FROM `Spotify.RecentlyPlayed` AS t,
UNNEST(t.artist) AS artists WITH OFFSET AS x
)
, artist_rank_model as (
  select *, row_number() over ( order by sum_app desc ) as weekly_rank
  from (
  select 
    max(artist_id) as artist_id, artists, count(artists) sum_app, 
  from a group by artists order by sum_app desc
  ) order by weekly_rank asc
)
# u listen to how many song of artists
, song_app_model as (
  select artists, 
  count(distinct ( a.song_name) ) as unique_song 
  
  from a group by artists order by unique_song desc
)
# minutes spend with artists
, minutes_spend_model as (
  select 
  artists, sum( a.minutes_spend ) minutes_spend from a group by artists order by minutes_spend 
  desc
)
, prefinal_model as (
select 
  ar.* , sa.unique_song, ms.minutes_spend 
  
from 
  artist_rank_model ar 
  
  left join song_app_model sa on ar.artists = sa.artists 
  left join minutes_spend_model ms on ar.artists = ms.artists
) 
# get how many playlist song appear in
select 
  alpha.*, 
  beta.appear_in_how_many_playlist 
  as appear_in_how_many_playlist

from prefinal_model alpha

left join (
with a as(
  select 

  artists_id[safe_offset(x)] as artist_id, artist, name as playlist_name

  from `Spotify.PlaylistItem` as t,

  unnest( t.artists_name ) as artist with offset as x 
  )
  select max( artist_id ) artist_id, artist, count( distinct (playlist_name)) as appear_in_how_many_playlist from a group by artist
) beta 

on alpha.artist_id = beta.artist_id

order by  minutes_spend desc, appear_in_how_many_playlist desc; 

######################################################

create or replace table Spotify.WeeklySumSong as 
# who song is top this week

with a as(
SELECT
  track_id, 
  song_name AS song_name,
  safe_divide( cast( track_duration_ms as float64 ) , 60000 ) as minutes_spend
FROM `Spotify.RecentlyPlayed`

)
, song_rank_model as (
  select 
    *, row_number() over ( order by sum_app desc ) as weekly_rank
  from (
    select 
      track_id, song_name, count(song_name) sum_app 
    from a 
    group by track_id, song_name order by sum_app desc
  ) 
  order by weekly_rank asc

)
, minutes_spen_model as (
 select 
  track_id, song_name, sum( a.minutes_spend ) minutes_spend 
  from a group by 
  song_name, track_id order by minutes_spend 
  desc
  )
, prefinal_model as ( 
  select 
    sr.track_id as song_id, sr.song_name, sr.sum_app, sr.weekly_rank, ms.minutes_spend
    
  from song_rank_model sr 
  left join minutes_spen_model ms on sr.track_id = ms.track_id
  )

select alpha.*, beta.appear_in_hpw_many_playlist from prefinal_model alpha
  left join (
  select 
  song_id, song_name, count( distinct (name) ) as appear_in_hpw_many_playlist

  from `Spotify.PlaylistItem` 

  group by song_id, song_name
    
  ) beta

  on alpha.song_id = beta.song_id;

######################################################

create or replace table Spotify.PlaylistSumArtist as 

with a as(

select max( artists_id  ) as artists_id, artists_name, 
       playlist_name, min(extract( year from album_release_date )) artist_class_year
from (
  select 
  t.artists_id[ safe_offset(x) ] as artists_id , artists_name, name playlist_name, 
  album_release_date

  from `Spotify.PlaylistItem` t,

  unnest( artists_name ) as artists_name with offset as x

)

group by artists_name, playlist_name

)
,song_per_playlist as (
  select 
    a.*, b.weekly_rank, b.minutes_spend 
  from a 
  left join `Spotify.WeeklySumArtist` b on a.artists_id = b.artist_id
)
,playist_rank as  (  
  select 
    playlist_name, sum( minutes_spend ) as sum_mins,   
    row_number() over ( order by sum( minutes_spend ) desc ) playlist_ranking  
  from song_per_playlist
  group by playlist_name
)

select 
  sp.*, pr.playlist_ranking, 
  row_number() over ( partition by sp.playlist_name order by minutes_spend desc ) as song_rangking_in_playlist
from song_per_playlist sp 
left join playist_rank pr on sp.playlist_name = pr.playlist_name 
order by playlist_ranking asc, song_rangking_in_playlist asc; 

######################################################
create or replace table Spotify.PlaylistSumSong as 

with a as(

select 
  song_id, song_name, name playlist_name, extract( year from album_release_date ) song_class_year

  from `Spotify.PlaylistItem` 

  group by all

  --order by appear_in_hpw_many_playlist desc

)
,song_per_playlist as (
  select 
    a.*, b.weekly_rank, b.minutes_spend 
  from a 
  left join `Spotify.WeeklySumSong` b on a.song_id = b.song_id
)
,playist_rank as  (  
  select 
    playlist_name, sum( minutes_spend ) as sum_mins,   
    row_number() over ( order by sum( minutes_spend ) desc ) playlist_ranking  
  from song_per_playlist
  group by playlist_name
)

select 
  sp.*, pr.playlist_ranking, 
  row_number() over ( partition by sp.playlist_name order by minutes_spend desc ) as song_rangking_in_playlist
from song_per_playlist sp 
left join playist_rank pr on sp.playlist_name = pr.playlist_name 
order by playlist_ranking asc, song_rangking_in_playlist asc; 

######################################################

create or replace table Spotify.Activity as 

# song and artist demographics
with a as(
select 
 
  DATETIME(cast( played_at as timestamp), "Asia/Kuala_Lumpur") as local_time,
  artist_id[ safe_offset(x)] as artist_id,
  track_id, 
  
  artist,
  song_name,

  album_name,
  album_timerange, 

  track_duration_ms,
  count( * ) over ( partition by track_id, played_at ) as total_played,

   from `Spotify.RecentlyPlayed` t,

  unnest( artist ) as artist with offset as x 
  )

select 
  extract( hour from local_time ) as hour_time, 
  format_datetime( '%A' , local_time ) as day_of_week,
  
  artist_id, 
  artist, 
  
  coalesce( song_id, track_id ) song_id,
  song_name, 
  safe_divide( 
    cast( track_duration_ms as float64), 60000 ) as duration_mins,  
  
  album_name, 
  format_datetime( '%Y' , album_timerange) as class_of_year,

  case when playlist_name is null then 'No Playlist' else playlist_name end as playlist_name,

  total_played
 from a 

 left join ( 

  select song_id, name as playlist_name from `Spotify.PlaylistItem`  

 ) beta on a.track_id = beta.song_id 
;

######################################################

create or replace table Spotify.GeminiSongData as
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

  coalesce( array_agg( alpha.song_id ignore nulls), 
            array_agg( beta.song_id ignore nulls) ) song_id, 
  
  coalesce( array_agg( alpha.song_name ignore nulls),
            array_agg( beta.song_name ignore nulls) ) song_name,
  
  coalesce( array_agg( alpha.song_class_year ignore nulls ),
            array_agg( cast( beta.class_of_year as int64) ignore nulls ))  song_class_year,
  
  coalesce( array_agg( alpha.minutes_spend ignore nulls ),
            array_agg( beta.duration_mins ignore nulls ))  minutes_spend,
  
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
  
  group by weekly_rank 
  order by weekly_rank asc
  
--) select max(weekly_rank) from ( 
--  with a as( select max(weekly_rank) ax from izz ) select * from izz cross join a  where weekly_rank != a.ax  ) 

;

######################################################

create or replace table Spotify.GeminiArtistData as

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
 unique_song as unique_song_played, 

  coalesce( array_agg( alpha.artists_id ignore nulls), 
            array_agg( beta.artist_id ignore nulls) ) artists_id, 
  
  coalesce( array_agg( alpha.artists_name ignore nulls),
            array_agg( beta.artist ignore nulls) ) artists_name,
  
  coalesce( array_agg( alpha.minutes_spend ignore nulls ),
            array_agg( beta.duration_mins ignore nulls ))  minutes_spend,
  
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
  
  group by weekly_rank, unique_song 
  order by weekly_rank asc
;

######################################################
end;