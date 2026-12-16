from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class SimilarPlayerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    player_id: int
    full_name: str
    season: str
    source_text: str
    similarity: float
    age: int | None = None
    position: str | None = None
    is_active: bool
    shared_traits: list[str] = []
    archetype: str | None = None
    role: str | None = None  # the archetype's short name ("Shot creator")
    own_role: str | None = None  # the same for the player asked about
    areas: list[dict] = []
    alike: list[dict] = []
    apart: list[dict] = []
    span: str = "season"  # "seasons": every season up to this one, the latest counting most
    seasons: list[dict] = []  # the other player's seasons and their weights, newest first
    own_seasons: list[dict] = []  # the same for the player asked about
    aspects: list[dict] = []  # what the learned model does not see: size, impact, matchups, clutch, consistency


class SimilarPlayerSearchRequest(BaseModel):
    player_id: int | None = None
    player_name: str | None = None
    season: str | None = None
    limit: int = Field(default=5, ge=1, le=50)
    min_age: int | None = Field(default=None, ge=0)
    max_age: int | None = Field(default=None, ge=0)
    position: str | None = None
    is_active: bool | None = None
    team_id: int | None = None  # NBA team id
    kind: Literal["overall", "style", "production", "custom"] = "overall"
    focus: list[str] = Field(default_factory=list, max_length=12)  # kind "custom": aspect keys from GET /search/aspects
    span: Literal["seasons", "season"] = "seasons"
    same_position: bool = False  # only players who share a listed position with him

    @model_validator(mode="after")
    def validate_reference_player(self):
        if self.player_id is None and not self.player_name:
            raise ValueError("Provide either player_id or player_name")

        if (
            self.min_age is not None
            and self.max_age is not None
            and self.min_age > self.max_age
        ):
            raise ValueError("min_age cannot be greater than max_age")

        return self


