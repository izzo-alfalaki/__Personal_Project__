#####################################################################################################
# @playlist_item
with raw as (
SELECT 
	item_id as song_id, item_name as song_name, item_duration_ms as song_duration_ms, 
    artists_id, artists_name, item_is_playable as song_availability, 
    item_explicit as song_explicity,
    
    item_album_id as album_id, item_album_name as album_name, 
    item_album_release_date as album_release_date, 
    item_album_album_type as release_type, album_artists_name, 
    
    added_at,
    working_palylist_id as playlist_id,
    
    cast( unique_timestamp as datetime) as unique_timestamp ,
    
    ROW_NUMBER() 
    over (
      PARTITION BY concat( a.working_palylist_id, a.item_id ) order by 
      cast( unique_timestamp as datetime ) desc ) as rn,
      
    b.name
    
    FROM playlist_items a left join (

	select name, id from (
  		select 
      			name, id,  
      			row_number() over ( partition by id ORDER BY CAST( 
        			unique_timestamp as DATETIME) desc ) as rn  
   		from playlist_list 
  		
  	) as latest_snapshot
  	where rn = 1

    ) b on working_palylist_id = b.id  
    
) 

SELECT * from raw where song_id is not null
;
# @end_of_playlist_item
#####################################################################################################
# @recently_played
select 
	played_at, track_id, track_name as song_name, track_type, artist, artist_id,
    track_album_name as album_name, track_album_release_date as album_timerange, track_duration_ms, track_album_album_type as album_type 
    
    ,unique_timestamp
    
from recently_played 
where 
    date( cast( unique_timestamp as DATETIME) ) BETWEEN '@start_date' and '@end_date';
# @end_of_recently_played
#####################################################################################################
# @top_artist
with a as(
	select 
        ROW_NUMBER() over (PARTITION BY cast( unique_timestamp as datetime) ) as x, 
        user_top_artists.* 
        
    from user_top_artists 
    where date( cast( unique_timestamp as DATETIME) ) BETWEEN '@start_date' and '@end_date'
 ) 
 
 select * from a where x < 21 order by  cast( unique_timestamp as datetime) desc, x asc
 ;
# @end_of_top_artist
#####################################################################################################
# @top_tracks
with a as(
	select 
        ROW_NUMBER() over (PARTITION BY cast( unique_timestamp as datetime)) as x, 
        users_top_tracks.* 
        
    from users_top_tracks
    where date(cast( unique_timestamp as DATETIME)) BETWEEN '@start_date' and '@end_date'
)

select 
	name, explicit, duration_ms, id, album_album_type, album_name, album_release_date, album_artists_name, album_artists_id, artists_name, artists_id, 
    x, cast( unique_timestamp as datetime) as unique_timestamp  
from a where x < 21 order by x asc 
# @end_of_top_tracks
#####################################################################################################
# @saved_tracks
with a as(
select 
	track_id as song_id, added_at as song_saved_at, 
	track_name as song_name, track_artists as song_artists,
    track_duration_ms as song_duration, track_type,
 
    track_explicit as song_explicity, track_disc_number as song_disc_num,  
    track_album_id as song_album_id, track_album_name as song_album_name,
    ROW_NUMBER() over ( PARTITION BY track_id ORDER BY cast( unique_timestamp as datetime) desc ) as rn
    
 from users_saved_tracks
 
) select * from a where rn =1;
# @end_of_saved_tracks
#####################################################################################################
# @saved_albums
with a as(
select 
	album_id, album_name, 
  	album_album_type, album_release_date, 
  	added_at, album_total_tracks, 
  	album_artists_name, album_artists_id, 
  	name as song_name_in_album, id as song_id_in_album, 
  	track_number as song_pos_in_album, ROW_NUMBER() over ( PARTITION BY concat( album_id, id) ORDER BY cast( unique_timestamp as datetime) desc ) as rn
    
 from users_saved_albums
 
) select * from a where rn =1 order by album_name asc, song_pos_in_album asc;
# @end_of_saved_albums
#####################################################################################################
# @following
select * from (
	select name, id, ROW_NUMBER() over ( PARTITION BY id ORDER BY cast( unique_timestamp as date ) desc ) as rn from users_following	
) raw

where rn = 1;
# @end_of_following
#####################################################################################################