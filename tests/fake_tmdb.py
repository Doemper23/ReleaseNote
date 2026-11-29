"""Hálózat nélküli TMDB-hamisítvány a tesztekhez."""
from __future__ import annotations


def _prov(flat=None, rent=None, buy=None):
    hu = {"link": "https://www.themoviedb.org/movie/1/watch?locale=HU"}
    for k, v in (("flatrate", flat), ("rent", rent), ("buy", buy)):
        if v:
            hu[k] = [{"provider_name": n, "display_priority": i} for i, n in enumerate(v)]
    return {"results": {"HU": hu}}


MOVIES = {
    101: {  # digitális premier, sok szavazat
        "id": 101, "title": "Az utolsó jelzés", "original_title": "The Last Signal", "release_date": "2026-10-02",
        "overview": "Egy rádiócsillagász üzenetet fog az űrből.", "poster_path": "/a.jpg", "backdrop_path": "/ab.jpg",
        "genres": [{"name": "Sci-Fi"}, {"name": "Dráma"}], "runtime": 128, "vote_average": 7.9, "vote_count": 840,
        "popularity": 210.0, "external_ids": {"imdb_id": "tt0000101"},
        "release_dates": {"results": [{"iso_3166_1": "US", "release_dates": [
            {"type": 3, "release_date": "2026-10-02T00:00:00.000Z"},
            {"type": 4, "release_date": "2026-11-28T00:00:00.000Z"}]}]},
        "watch/providers": _prov(rent=["Apple TV", "Google Play Movies"], buy=["Apple TV"]),
        "credits": {"crew": [{"job": "Director", "name": "Kovács Anna"}],
                    "cast": [{"name": "A Színész"}, {"name": "B Színész"}]},
        "videos": {"results": [{"site": "YouTube", "type": "Trailer", "key": "xyz"}]},
    },
    102: {  # csak mozi (CAM/TS kockázat) -> kiesik
        "id": 102, "title": "Csak moziban", "original_title": "Theatrical Only", "release_date": "2026-11-20",
        "overview": "", "poster_path": "/b.jpg", "genres": [], "vote_average": 6.0, "vote_count": 30, "popularity": 90,
        "release_dates": {"results": [{"iso_3166_1": "US", "release_dates": [
            {"type": 3, "release_date": "2026-11-20T00:00:00.000Z"}]}]},
        "watch/providers": {"results": {}}, "credits": {}, "videos": {},
    },
    103: {  # streaming original, kevés szavazat, magyar leírás nincs
        "id": 103, "title": "Csendes part", "original_title": "Quiet Shore", "release_date": "2026-11-27",
        "overview": "", "poster_path": "/c.jpg", "genres": [{"name": "Thriller"}], "runtime": 101,
        "vote_average": 6.4, "vote_count": 8, "popularity": 60.0,
        "release_dates": {"results": [{"iso_3166_1": "US", "release_dates": [
            {"type": 4, "release_date": "2026-11-27T00:00:00.000Z"}]}]},
        "watch/providers": _prov(flat=["Netflix"]), "credits": {"crew": [], "cast": []}, "videos": {},
    },
}


MOVIES[104] = {  # koreai film, csak KR digitális premier, alacsony popularity
    "id": 104, "title": "Hajnali eső", "original_title": "새벽비", "original_language": "ko", "release_date": "2026-09-10",
    "overview": "Szöuli családi dráma.", "poster_path": "/k.jpg", "genres": [{"name": "Dráma"}], "runtime": 117,
    "vote_average": 7.6, "vote_count": 140, "popularity": 3.0, "production_countries": [{"iso_3166_1": "KR"}],
    "release_dates": {"results": [{"iso_3166_1": "KR", "release_dates": [
        {"type": 3, "release_date": "2026-09-10T00:00:00.000Z"},
        {"type": 4, "release_date": "2026-11-26T00:00:00.000Z"}]}]},
    "watch/providers": _prov(rent=["Rakuten TV"]), "credits": {"crew": [{"job": "Director", "name": "Kim Ji"}], "cast": []},
    "videos": {},
}
MOVIES[105] = {  # francia film, FR digitális premier
    "id": 105, "title": "A hosszú nyár", "original_title": "Le long été", "original_language": "fr",
    "release_date": "2026-08-01", "overview": "Nyári történet Bretagne-ban.", "poster_path": "/f.jpg",
    "genres": [{"name": "Romantikus"}], "runtime": 99, "vote_average": 6.9, "vote_count": 60, "popularity": 2.2,
    "production_countries": [{"iso_3166_1": "FR"}],
    "release_dates": {"results": [{"iso_3166_1": "FR", "release_dates": [
        {"type": 4, "release_date": "2026-11-28T00:00:00.000Z"}]}]},
    "watch/providers": _prov(flat=["MUBI"]), "credits": {}, "videos": {},
}
MOVIES[106] = {  # túl alacsony popularity angol film -> kiesik
    "id": 106, "title": "Ismeretlen", "original_title": "Unknown", "original_language": "en", "release_date": "2026-11-01",
    "popularity": 2.0, "vote_average": 5, "vote_count": 3,
    "release_dates": {"results": [{"iso_3166_1": "US", "release_dates": [{"type": 4, "release_date": "2026-11-28T00:00:00.000Z"}]}]},
    "watch/providers": {"results": {}},
}
for _m in MOVIES.values():
    _m.setdefault("original_language", "en")


class FakeTMDB:
    def __init__(self):
        self.calls = []

    def get(self, path, **params):
        self.calls.append((path, params))
        if path == "/discover/movie":
            return {"page": 1, "total_pages": 1, "results": [
                {"id": i, "popularity": m["popularity"], "original_language": m["original_language"]}
                for i, m in MOVIES.items()]}
        kind, tid = path.strip("/").split("/")
        d = dict(MOVIES[int(tid)])
        if params.get("language") == "en-US":
            d["overview"] = "English overview of " + d["original_title"]
        return d
