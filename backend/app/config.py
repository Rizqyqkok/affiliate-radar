from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "Affiliate Radar"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = True
    DATABASE_URL: str

    # Optional official Shopee Affiliate Open API credentials (keep only in .env)
    SHOPEE_AFFILIATE_APP_ID: str | None = None
    SHOPEE_AFFILIATE_SECRET: str | None = None
    SHOPEE_AFFILIATE_API_URL: str = "https://open-api.affiliate.shopee.co.id/graphql"

    # Optional official TikTok Shop Affiliate Open API credentials (keep only in .env)
    TIKTOK_SHOP_APP_KEY: str | None = None
    TIKTOK_SHOP_APP_SECRET: str | None = None
    TIKTOK_SHOP_ACCESS_TOKEN: str | None = None
    TIKTOK_SHOP_API_URL: str = "https://open-api.tiktokglobalshop.com"

    # Optional background scheduler (disabled by default for local dev)
    ENABLE_SCHEDULER: bool = False
    SCHEDULER_INTERVAL_MINUTES: int = 60

    # Optional external agent / Muse.ai integration & public tunnel protection
    AGENT_API_KEY: str | None = None
    PUBLIC_API_KEY_REQUIRED: bool = False
    TRUST_LOCALHOST_WITHOUT_KEY: bool = True
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Optional fal.ai video generation credentials & daily safety cap (keep only in .env)
    FAL_KEY: str | None = None
    FAL_MAX_DAILY_VIDEOS: int = 5

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
