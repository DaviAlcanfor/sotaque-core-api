"""A API do app: cada app Django registra o próprio router aqui."""

from ninja import NinjaAPI

from accounts.api import chat_link_router, device_router, internal_router, profile_router
from accounts.api import router as accounts_router
from analytics.api import router as analytics_router
from catalog.api import router as catalog_router
from learning.api import router as learning_router
from learning.push_api import router as push_router

api = NinjaAPI(title="Sotaque core API", version="1")

api.add_router("/catalog", catalog_router)
api.add_router("/me", learning_router)
api.add_router("/me/reminders", accounts_router)
api.add_router("/me/profile", profile_router)
api.add_router("/me/devices", device_router)
api.add_router("/me/chat-link", chat_link_router)
api.add_router("/internal", analytics_router)
api.add_router("/internal", internal_router)
api.add_router("/internal", push_router)
