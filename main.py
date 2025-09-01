from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Literal, Optional
from instagrapi import Client
from instagrapi.exceptions import ChallengeRequired, TwoFactorRequired, LoginRequired
from instagrapi.mixins.challenge import ChallengeChoice

app = FastAPI()

class LoginRequest(BaseModel):
    username: str
    password: str
    challenge_type: Optional[Literal["sms", "email"]] = None
    challenge_code: Optional[str] = None

@app.post("/analyze")
def analyze_user(data: LoginRequest):
    cl = Client()

    # Manejo del challenge de forma manual con el código provisto
    if data.challenge_code:
        def challenge_code_handler(username, choice):
            return data.challenge_code
        cl.challenge_code_handler = challenge_code_handler

    # Se requiere por si Instagram solicita cambio de contraseña
    def change_password_handler(username):
        raise HTTPException(status_code=401, detail="Instagram requiere cambiar la contraseña.")

    cl.change_password_handler = change_password_handler

    try:
        # Si challenge_code está presente, ya lo usará automáticamente
        cl.login(data.username, data.password)
    except TwoFactorRequired:
        raise HTTPException(status_code=401, detail="Autenticación en dos pasos requerida.")
    except ChallengeRequired:
        raise HTTPException(status_code=401, detail="Challenge requerido. Ingresa el código recibido por SMS o Email.")
    except LoginRequired:
        raise HTTPException(status_code=401, detail="Login requerido o fallido.")
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"Login fallido: {str(e)}")

    # Obtener followers y following
    try:
        user_id = cl.user_id_from_username(data.username)
        followers = cl.user_followers(user_id)
        following = cl.user_following(user_id)

        followers_usernames = {user.username for user in followers.values()}
        following_usernames = {user.username for user in following.values()}

        not_following_back = list(following_usernames - followers_usernames)
        fans = list(followers_usernames - following_usernames)

        return {
            "username": data.username,
            "followers_count": len(followers),
            "following_count": len(following),
            "not_following_back": not_following_back,
            "fans": fans
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error obteniendo seguidores: {str(e)}")
