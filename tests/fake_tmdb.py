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

TV = {
    201: {
        "id": 201, "name": "Északi fény", "original_name": "Northern Light", "overview": "Krimisorozat.",
        "poster_path": "/t.jpg", "genres": [{"name": "Krimi"}], "episode_run_time": [52], "vote_average": 8.2,
        "vote_count": 1200, "popularity": 150.0, "created_by": [{"name": "Nagy Péter"}],
        "seasons": [{"season_number": 1, "air_date": "2024-03-01"},
                    {"season_number": 2, "air_date": "2026-11-28", "overview": "A második évad.", "poster_path": "/t2.jpg"}],
        "watch/providers": _prov(flat=["HBO Max"]), "credits": {"cast": [{"name": "C Színész"}]},
        "external_ids": {"imdb_id": "tt0000201"}, "videos": {},
    },
    202: {  # heti epizód, nincs évadpremier az ablakban -> kiesik
        "id": 202, "name": "Folytatásos", "original_name": "Ongoing", "overview": "", "poster_path": None,
        "genres": [], "vote_average": 7.0, "vote_count": 100, "popularity": 80.0,
        "seasons": [{"season_number": 1, "air_date": "2026-10-01"}],
        "watch/providers": _prov(flat=["Disney+"]), "credits": {}, "videos": {},
    },
}


class FakeTMDB:
    def __init__(self):
        self.calls = []

    def get(self, path, **params):
        self.calls.append((path, params))
        if path == "/discover/movie":
            return {"page": 1, "total_pages": 1, "results": [{"id": i, "popularity": m["popularity"]} for i, m in MOVIES.items()]}
        if path == "/discover/tv":
            return {"page": 1, "total_pages": 1, "results": [{"id": i, "popularity": t["popularity"]} for i, t in TV.items()]}
        kind, tid = path.strip("/").split("/")
        if kind == "movie":
            d = dict(MOVIES[int(tid)])
            if params.get("language") == "en-US":
                d["overview"] = "English overview of " + d["original_title"]
            return d
        return dict(TV[int(tid)])
