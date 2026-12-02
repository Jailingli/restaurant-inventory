from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Restaurant Inventory"
    environment: str = "development"
    database_url: str = "mysql+pymysql://inventory:inventory@localhost:3306/restaurant_inventory"
    secret_key: str = "dev-only-secret-change-me"
    access_token_minutes: int = 480

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @model_validator(mode="after")
    def reject_insecure_production_settings(self) -> "Settings":
        if self.environment.lower() == "production":
            if "change" in self.secret_key.lower():
                raise ValueError("生产环境必须设置强随机 SECRET_KEY")
            if "inventory:inventory" in self.database_url or "root-change-me" in self.database_url:
                raise ValueError("生产环境必须修改数据库密码")
        return self


settings = Settings()
