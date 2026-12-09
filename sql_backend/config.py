from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "Chinook.db"


# ALLOWED_TABLES = {
#     "Artist",
#     "Album",
#     "Track",
#     "Genre",
#     "MediaType",
#     "Invoice",
#     "InvoiceLine",
#     "Playlist",
#     "PlaylistTrack"
#    
# }
ALLOWED_TABLES = {
    "Album",
    "Artist",
    "Customer",
    "Employee",
    "Genre",
    "Invoice",
    "InvoiceLine",
    "MediaType",
    "Playlist",
    "PlaylistTrack",
    "Track"
}


# BLOCKED_COLUMNS = {
#     ("invoice", "customerid"),
#     ("invoice", "billingaddress"),
#     ("invoice", "billingpostalcode")
# }
BLOCKED_COLUMNS = set()


ALLOWED_FUNCTIONS = {
    "count", "sum", "avg", "min", "max",
    "round", "abs", "lower", "upper",
    "length", "substr", "coalesce",
    "ifnull", "nullif", "strftime",
    "date", "datetime", "trim", "like",
    "cast", "total", "group_concat"
}


MAX_ROWS = 50


QUERY_TIMEOUT = 5


MAX_ATTEMPTS = 3


MAX_EDITS = 3


MAX_QUESTION_LENGTH = 4000


MAX_RESULT_BYTES = 30000
