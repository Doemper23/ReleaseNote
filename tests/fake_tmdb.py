"""Hálózat nélküli TMDB-hamisítvány a tesztekhez."""
from __future__ import annotations


def _prov(**regions):
    """_prov(US={"flatrate": ["Netflix"]}, HU={...}) -> watch/providers blokk"""
    res = {}
    for cc, kinds in regions.items():
        e = {"link": f"https://www.themoviedb.org/movie/1/watch?locale={cc}"}
        for k, names in kinds.items():
            e[k] = [{"provider_name": n, "display_priority": i} for i, n in enumerate(names)]
        res[cc] = e
    return {"results": res}


def _rd(**dates):
    """_rd(US=[(4, "2026-11-28")]) -> release_dates blokk"""
    return {"results": [{"iso_3166_1": cc, "release_dates": [
        {"type": t, "release_date": f"{d}T00:00:00.000Z"} for t, d in rows]} for cc, rows in dates.items()]}


def _tr(hu=None, en=None, en_overview=""):
    out = []
    if hu:
        out.append({"iso_639_1": "hu", "data": {"title": hu, "overview": ""}})
    if en or en_overview:
        out.append({"iso_639_1": "en", "data": {"title": en or "", "overview": en_overview}})
    return {"translations": out}


MOVIES = {
    101: {  # első digitális megjelenés a világon: USA, nov. 28 – Apple TV / Amazon
        "id": 101, "title": "Az utolsó jelzés", "original_title": "The Last Signal", "original_language": "en",
        "release_date": "2026-10-02", "overview": "Egy rádiócsillagász üzenetet fog az űrből.",
        "poster_path": "/a.jpg", "backdrop_path": "/ab.jpg", "genres": [{"name": "Sci-Fi"}, {"name": "Dráma"}],
        "runtime": 128, "vote_average": 7.9, "vote_count": 840, "popularity": 210.0,
        "production_countries": [{"iso_3166_1": "US"}, {"iso_3166_1": "GB"}],
        "external_ids": {"imdb_id": "tt0000101"},
        "release_dates": _rd(US=[(3, "2026-10-02"), (4, "2026-11-28")], DE=[(4, "2026-12-01")]),
        "watch/providers": _prov(US={"rent": ["Apple TV", "Amazon Video"], "buy": ["Apple TV"]},
                                 HU={"rent": ["Apple TV"]}),
        "credits": {"crew": [{"job": "Director", "name": "Kovács Anna"}],
                    "cast": [{"name": "A Színész"}, {"name": "B Színész"}]},
        "videos": {"results": [{"site": "YouTube", "type": "Trailer", "key": "xyz"}]},
        "translations": _tr(hu="Az utolsó jelzés", en="The Last Signal"),
    },
    102: {  # csak mozi -> nincs digitális dátum
        "id": 102, "title": "Csak moziban", "original_title": "Theatrical Only", "original_language": "en",
        "release_date": "2026-11-20", "poster_path": "/b.jpg", "genres": [], "vote_average": 6.0, "vote_count": 30,
        "popularity": 90, "release_dates": _rd(US=[(3, "2026-11-20")]), "watch/providers": {"results": {}},
        "credits": {}, "videos": {}, "translations": _tr(),
    },
    103: {  # Netflix-film, magyar cím is van
        "id": 103, "title": "Csendes part", "original_title": "Quiet Shore", "original_language": "en",
        "release_date": "2026-11-27", "overview": "", "poster_path": "/c.jpg", "genres": [{"name": "Thriller"}],
        "runtime": 101, "vote_average": 6.4, "vote_count": 8, "popularity": 60.0,
        "production_countries": [{"iso_3166_1": "US"}],
        "release_dates": _rd(US=[(4, "2026-11-27")], HU=[(4, "2026-11-27")]),
        "watch/providers": _prov(US={"flatrate": ["Netflix"]}, HU={"flatrate": ["Netflix"]}),
        "credits": {"crew": [], "cast": []}, "videos": {},
        "translations": _tr(hu="Csendes part", en="Quiet Shore", en_overview="English overview of Quiet Shore"),
    },
    104: {  # koreai film, csak angol cím: SkyShowtime nem, de Netflix KR-ben
        "id": 104, "title": "새벽비", "original_title": "새벽비", "original_language": "ko", "release_date": "2026-09-10",
        "overview": "Szöuli családi dráma.", "poster_path": "/k.jpg", "genres": [{"name": "Dráma"}], "runtime": 117,
        "vote_average": 7.6, "vote_count": 140, "popularity": 3.0, "production_countries": [{"iso_3166_1": "KR"}],
        "release_dates": _rd(KR=[(3, "2026-09-10"), (4, "2026-11-26")]),
        "watch/providers": _prov(KR={"flatrate": ["Netflix"]}),
        "credits": {"crew": [{"job": "Director", "name": "Kim Ji"}], "cast": []}, "videos": {},
        "translations": _tr(en="Dawn Rain"),
    },
    105: {  # francia film: FR-ben MUBI
        "id": 105, "title": "A hosszú nyár", "original_title": "Le long été", "original_language": "fr",
        "release_date": "2026-08-01", "overview": "Nyári történet Bretagne-ban.", "poster_path": "/f.jpg",
        "genres": [{"name": "Romantikus"}], "runtime": 99, "vote_average": 6.9, "vote_count": 60, "popularity": 2.2,
        "production_countries": [{"iso_3166_1": "FR"}],
        "release_dates": _rd(FR=[(4, "2026-11-28")]),
        "watch/providers": _prov(FR={"flatrate": ["MUBI"]}), "credits": {}, "videos": {},
        "translations": _tr(hu="A hosszú nyár", en="The Long Summer"),
    },
    106: {  # túl ismeretlen angol film -> népszerűségi szűrő
        "id": 106, "title": "Ismeretlen", "original_title": "Unknown", "original_language": "en",
        "release_date": "2026-11-01", "popularity": 2.0, "vote_average": 5, "vote_count": 3,
        "release_dates": _rd(US=[(4, "2026-11-28")]), "watch/providers": _prov(US={"rent": ["Apple TV"]}),
        "credits": {}, "videos": {}, "translations": _tr(),
    },
    107: {  # AZ ESET, AMI A HIBÁT OKOZTA: az USA-ban már augusztus óta online, most jött Franciaországba
        "id": 107, "title": "Régi film", "original_title": "Old News", "original_language": "en",
        "release_date": "2026-06-10", "popularity": 120.0, "vote_average": 7.2, "vote_count": 500,
        "genres": [], "release_dates": _rd(US=[(4, "2026-08-01")], FR=[(4, "2026-11-28")]),
        "watch/providers": _prov(FR={"rent": ["Apple TV"]}), "credits": {}, "videos": {}, "translations": _tr(),
    },
    108: {  # első megjelenés friss, de csak helyi (nem nagy nemzetközi) platformon
        "id": 108, "title": "Helyi", "original_title": "Helyi", "original_language": "pl",
        "release_date": "2026-11-01", "popularity": 30.0, "vote_average": 6.5, "vote_count": 40, "genres": [],
        "release_dates": _rd(PL=[(4, "2026-11-28")]), "watch/providers": _prov(PL={"flatrate": ["Polsat Box Go"]}),
        "credits": {}, "videos": {}, "translations": _tr(),
    },
}


class FakeTMDB:
    def __init__(self):
        self.calls = []

    def get(self, path, **params):
        self.calls.append((path, params))
        if path == "/discover/movie":
            return {"page": 1, "total_pages": 1, "results": [
                {"id": i, "popularity": m["popularity"], "original_language": m["original_language"]}
                for i, m in MOVIES.items()]}
        _, tid = path.strip("/").split("/")
        return dict(MOVIES[int(tid)])
