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

  track_duration_ms

   from `Spotify.RecentlyPlayed` t,

  unnest( artist ) as artist with offset as x 
  )

select 
  extract( hour from local_time ) as hour_time, 
  format_datetime( '%A' , local_time ) as day_of_week,
  
  artist, song_name, 
  safe_divide( 
    cast( track_duration_ms as float64), 60000 ) as duration_mins, playlist_name, 
  
  album_name, 
  format_datetime( '%Y' , album_timerange) as class_of_year
 from a 

 left join ( 

  select song_id, name as playlist_name from `Spotify.PlaylistItem`  

 ) beta on a.track_id = beta.song_id ;

######################################################
