from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from urllib.parse import urlsplit


DEEPSEEK_CHAT_COMPLETIONS_URL = "https://api.deepseek.com/chat/completions"
DEFAULT_DEEPSEEK_MODEL = "deepseek-flash"


class Settings(BaseSettings):
    database_url: str = "sqlite:///./food_guide.db"
    secret_key: str = Field(
        default="development-only-secret-change-this-before-use", alias="JWT_SECRET"
    )
    cors_origins: str = "http://localhost:5173,http://localhost:4173"
    admin_email: str = "admin@example.com"
    admin_password: str = "change-me-now"
    ai_search_url: str = ""
    ai_search_key: str = ""
    ai_itinerary_url: str = ""
    ai_itinerary_key: str = ""
    ai_itinerary_model: str = ""
    ai_itinerary_provider: str = "deepseek"
    ai_itinerary_deepseek_url: str = ""
    ai_itinerary_deepseek_key: str = ""
    ai_itinerary_deepseek_model: str = ""
    deepseek_api_key: str = ""
    deepseek_model: str = ""
    ai_timeout_ms: int = 15000
    ai_itinerary_timeout_ms: int = 120000
    ai_itinerary_use_backend_data: bool = False
    osm_overpass_url: str = "https://overpass-api.de/api/interpreter"
    osm_nominatim_url: str = "https://nominatim.openstreetmap.org/search"
    osm_user_agent: str = "FoodGuide/1.0 (https://github.com/yasuoThongThao7/Food_Project)"
    osm_timeout_ms: int = 10000
    ai_min_conf: float = 0.4
    mock_ai: bool = False

    model_config = SettingsConfigDict(env_file=".env", extra="ignore", populate_by_name=True)

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def deepseek_itinerary_url(self) -> str:
        url = self.ai_itinerary_deepseek_url.strip().rstrip("/")
        if not url:
            return DEEPSEEK_CHAT_COMPLETIONS_URL
        if urlsplit(url).path in ("", "/"):
            return f"{url}/chat/completions"
        return url

    @property
    def deepseek_itinerary_key(self) -> str:
        return self.deepseek_api_key or self.ai_itinerary_deepseek_key

    @property
    def deepseek_itinerary_model(self) -> str:
        return self.deepseek_model or self.ai_itinerary_deepseek_model or DEFAULT_DEEPSEEK_MODEL


settings = Settings()

if settings.secret_key == "development-only-secret-change-this-before-use" and not settings.mock_ai:
    raise RuntimeError(
        "JWT_SECRET must be changed before starting outside MOCK_AI=true mode"
    )
