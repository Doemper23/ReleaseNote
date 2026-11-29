"""Származás szerinti csoportosítás (angol nyelvű / európai / ázsiai / egyéb)."""
from __future__ import annotations

EUROPE = {
    "AL", "AD", "AT", "BA", "BE", "BG", "BY", "CH", "CY", "CZ", "DE", "DK", "EE", "ES", "FI", "FR", "GB", "GR",
    "HR", "HU", "IE", "IS", "IT", "LI", "LT", "LU", "LV", "MC", "MD", "ME", "MK", "MT", "NL", "NO", "PL", "PT",
    "RO", "RS", "SE", "SI", "SK", "SM", "UA", "XK",
}
ASIA = {
    "AF", "BD", "BN", "BT", "CN", "GE", "HK", "ID", "IL", "IN", "IR", "IQ", "JO", "JP", "KH", "KR", "KZ", "LA",
    "LB", "LK", "MM", "MN", "MO", "MY", "NP", "PH", "PK", "SG", "TH", "TR", "TW", "UZ", "VN",
}
EURO_LANGS = {
    "fr", "de", "it", "es", "pt", "nl", "sv", "da", "no", "nb", "fi", "is", "pl", "cs", "sk", "hu", "ro", "bg",
    "el", "hr", "sr", "bs", "sl", "et", "lv", "lt", "uk", "ca", "eu", "gl", "ga",
}
ASIAN_LANGS = {"ja", "ko", "zh", "cn", "yue", "th", "vi", "id", "ms", "tl", "hi", "ta", "te", "ml", "kn", "bn",
               "mr", "pa", "ur", "fa", "tr", "he", "ka", "kk", "mn"}

LANG_HU = {
    "en": "angol", "fr": "francia", "de": "német", "it": "olasz", "es": "spanyol", "pt": "portugál",
    "nl": "holland", "sv": "svéd", "da": "dán", "no": "norvég", "nb": "norvég", "fi": "finn", "pl": "lengyel",
    "cs": "cseh", "sk": "szlovák", "hu": "magyar", "ro": "román", "el": "görög", "uk": "ukrán", "ja": "japán",
    "ko": "koreai", "zh": "kínai", "cn": "kantoni", "yue": "kantoni", "th": "thai", "hi": "hindi", "ta": "tamil",
    "te": "telugu", "ml": "malajálam", "tr": "török", "fa": "perzsa", "he": "héber", "id": "indonéz",
    "vi": "vietnámi", "tl": "filippínó", "is": "izlandi",
}

GROUP_TITLES = {
    "english": "Angol nyelvű premierek",
    "europe": "Európai filmek",
    "asia": "Ázsiai filmek",
    "other": "A nagyvilágból",
}


def origin_group(lang: str, countries: list[str]) -> str:
    """Elsődlegesen a nyelv dönt, kétes esetben a gyártó ország."""
    if lang in ASIAN_LANGS:
        return "asia"
    if lang in EURO_LANGS:
        return "europe"
    if lang == "en":
        # angol nyelvű, de pl. brit/ír produkció is ide kerül – ez "angol nyelvű"
        return "english"
    cs = set(countries)
    if cs & ASIA:
        return "asia"
    if cs & EUROPE:
        return "europe"
    return "other"


def lang_hu(code: str) -> str:
    return LANG_HU.get(code, code)


COUNTRY_HU = {
    "US": "USA", "GB": "Egyesült Királyság", "DE": "Németország", "FR": "Franciaország", "IT": "Olaszország",
    "ES": "Spanyolország", "NL": "Hollandia", "SE": "Svédország", "DK": "Dánia", "NO": "Norvégia",
    "FI": "Finnország", "PL": "Lengyelország", "CZ": "Csehország", "HU": "Magyarország", "KR": "Dél-Korea",
    "JP": "Japán", "CN": "Kína", "HK": "Hongkong", "TW": "Tajvan", "IN": "India", "TH": "Thaiföld",
    "CA": "Kanada", "AU": "Ausztrália", "IE": "Írország", "BE": "Belgium", "AT": "Ausztria", "CH": "Svájc",
    "PT": "Portugália", "GR": "Görögország", "TR": "Törökország", "RU": "Oroszország", "UA": "Ukrajna",
    "MX": "Mexikó", "BR": "Brazília", "AR": "Argentína", "ID": "Indonézia", "VN": "Vietnám",
    "PH": "Fülöp-szigetek", "MY": "Malajzia", "SG": "Szingapúr", "IL": "Izrael", "IR": "Irán",
    "ZA": "Dél-afrikai Köztársaság", "NZ": "Új-Zéland", "RO": "Románia", "BG": "Bulgária", "HR": "Horvátország",
    "RS": "Szerbia", "SK": "Szlovákia", "SI": "Szlovénia", "EE": "Észtország", "LV": "Lettország",
    "LT": "Litvánia", "IS": "Izland", "LU": "Luxemburg", "EG": "Egyiptom", "SA": "Szaúd-Arábia",
    "AE": "Egyesült Arab Emírségek", "CL": "Chile", "CO": "Kolumbia", "PE": "Peru", "NG": "Nigéria",
    "LB": "Libanon", "PK": "Pakisztán", "BD": "Banglades", "KZ": "Kazahsztán", "GE": "Grúzia",
}


def country_hu(code: str) -> str:
    return COUNTRY_HU.get(code, code)
