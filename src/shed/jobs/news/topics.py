from typing import Literal, get_args

# The fixed topic list. Ids follow the categories GNews and NewsAPI use, so they
# line up with what other news tools call the same sections. trunk's settings
# page and the bucket files use these same ids.
Topic = Literal[
    "general",
    "world",
    "business",
    "technology",
    "science",
    "health",
    "sports",
    "entertainment",
]
TOPICS: tuple[Topic, ...] = get_args(Topic)

Language = Literal["en", "es"]
LANGUAGES: tuple[Language, ...] = get_args(Language)
