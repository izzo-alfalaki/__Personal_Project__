from config.config import *

data = get_json( 'spotify' )

CLIENT_ID = data.get( 'client_id', None )
CLIENT_SECRET = data.get( 'client_secret', None )
REDIRECT_URI = data.get( 'redirect_uri', None )

def test_env():
    if CLIENT_ID is None or CLIENT_SECRET is None:
        raise ValueError( 'Both client config is Nonetype' )

    else:
        for key in [ CLIENT_ID, CLIENT_SECRET ]:
            mask_str = str(key)[:5]
            key16 = "*" *16
            print( f"{mask_str}{key16}" )