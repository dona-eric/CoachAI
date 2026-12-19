from typing import Literal

from pydantic import BaseModel, ConfigDict

Level = Literal["debutant", "intermediaire", "avance"]
Goal = Literal["perte-de-poids", "prise-de-masse", "endurance", "sante"]
Meal = Literal["matin", "midi", "soir", "collation"]


class Message(BaseModel):
    message: str


class MongoModel(BaseModel):
    """Modèle de réponse tolérant : garde les champs supplémentaires des documents existants."""

    model_config = ConfigDict(extra="allow", populate_by_name=True)
