"""Languages of the phone's own screens (volume screen, messages).

The language is sent in the heartbeat as a Windows language id (LCID). The phone reads
back the language it really uses: languages it doesn't have become English, close
relatives become their main language (de-CH -> de, nn -> nb, eu -> es).

    get_languages()            codes the phone really supports
    get_languages("mappings")  codes the phone replaces, and by what
    get_languages("all")       every code you can pass (supported or mapped)

`cx300 language --scan` measures all of this on a connected phone.
"""
from __future__ import annotations

# Windows LCIDs. Codes the phone supports natively use the short form ("de", not "de-DE").
LCIDS: dict[str, int] = {
    # supported (measured)
    "en": 0x0409, "de": 0x0407, "fr": 0x040C, "es": 0x0C0A, "nl": 0x0413, "it": 0x0410,
    "ar": 0x0401, "bg": 0x0402, "ca": 0x0403, "cs": 0x0405, "da": 0x0406, "el": 0x0408,
    "fi": 0x040B, "he": 0x040D, "hu": 0x040E, "ja": 0x0411, "ko": 0x0412, "nb": 0x0414,
    "pl": 0x0415, "pt-BR": 0x0416, "pt-PT": 0x0816, "ro": 0x0418, "ru": 0x0419, "hr": 0x041A,
    "sk": 0x041B, "sv": 0x041D, "th": 0x041E, "tr": 0x041F, "uk": 0x0422, "sl": 0x0424,
    "et": 0x0425, "lv": 0x0426, "lt": 0x0427, "hi": 0x0439, "kk": 0x043F, "sr-Latn": 0x081A,
    "zh-CN": 0x0804, "zh-TW": 0x0404, "zh-HK": 0x0C04,
    # regional variants
    "en-GB": 0x0809, "en-AU": 0x0C09, "en-CA": 0x1009, "en-NZ": 0x1409, "en-IE": 0x1809,
    "en-ZA": 0x1C09, "en-IN": 0x4009, "en-SG": 0x4809, "en-PH": 0x3409,
    "de-CH": 0x0807, "de-AT": 0x0C07, "de-LU": 0x1007, "de-LI": 0x1407,
    "fr-BE": 0x080C, "fr-CA": 0x0C0C, "fr-CH": 0x100C, "fr-LU": 0x140C, "fr-MC": 0x180C,
    "es-trad": 0x040A, "es-MX": 0x080A, "es-AR": 0x2C0A, "es-CO": 0x240A, "es-CL": 0x340A,
    "es-PE": 0x280A, "es-VE": 0x200A, "es-US": 0x540A,
    "it-CH": 0x0810, "nl-BE": 0x0813, "sv-FI": 0x081D, "ro-MD": 0x0818, "ru-MD": 0x0819,
    "ar-EG": 0x0C01, "ar-MA": 0x1801, "ar-AE": 0x3801, "ar-IQ": 0x0801,
    "zh-SG": 0x1004, "zh-MO": 0x1404, "hr-BA": 0x101A,
    "sr-Cyrl": 0x0C1A, "sr-Latn-RS": 0x241A, "sr-Cyrl-RS": 0x281A, "bs": 0x141A,
    "nn": 0x0814, "az": 0x042C, "az-Cyrl": 0x082C, "uz": 0x0443, "uz-Cyrl": 0x0843,
    "ms-BN": 0x083E,
    # other languages
    "af": 0x0436, "am": 0x045E, "as": 0x044D, "ba": 0x046D, "be": 0x0423, "bn": 0x0445,
    "bo": 0x0451, "br": 0x047E, "co": 0x0483, "cy": 0x0452, "dv": 0x0465, "eu": 0x042D,
    "fa": 0x0429, "fil": 0x0464, "fo": 0x0438, "fy": 0x0462, "ga": 0x083C, "gd": 0x0491,
    "gl": 0x0456, "gsw": 0x0484, "gu": 0x0447, "ha": 0x0468, "hsb": 0x042E, "hy": 0x042B,
    "id": 0x0421, "ig": 0x0470, "is": 0x040F, "iu": 0x045D, "ka": 0x0437, "kl": 0x046F,
    "km": 0x0453, "kn": 0x044B, "kok": 0x0457, "ky": 0x0440, "lb": 0x046E, "lo": 0x0454,
    "mi": 0x0481, "mk": 0x042F, "ml": 0x044C, "mn": 0x0450, "mr": 0x044E, "ms": 0x043E,
    "mt": 0x043A, "ne": 0x0461, "oc": 0x0482, "or": 0x0448, "pa": 0x0446, "ps": 0x0463,
    "rm": 0x0417, "rw": 0x0487, "sa": 0x044F, "sah": 0x0485, "se": 0x043B, "si": 0x045B,
    "sq": 0x041C, "sw": 0x0441, "syr": 0x045A, "ta": 0x0449, "te": 0x044A, "tg": 0x0428,
    "tk": 0x0442, "tn": 0x0432, "tt": 0x0444, "ug": 0x0480, "ur": 0x0420, "vi": 0x042A,
    "wo": 0x0488, "xh": 0x0434, "yo": 0x046A, "zu": 0x0435,
}
ALIASES = {"zh": "zh-CN", "pt": "pt-BR", "sr": "sr-Latn", "no": "nb"}

# What the phone uses for each code, measured with `cx300 language --scan` on a CX300 R2
# (firmware 1.20). de-AT and tt come from an earlier run: in this one their reading
# collided with a heartbeat (fixed since).
USES: dict[str, str] = {
    "en": "en", "de": "de", "fr": "fr", "es": "es", "nl": "nl", "it": "it", "ar": "ar",
    "bg": "bg", "ca": "ca", "cs": "cs", "da": "da", "el": "el", "fi": "fi", "he": "he",
    "hu": "hu", "ja": "ja", "ko": "ko", "nb": "nb", "pl": "pl", "pt-BR": "pt-BR",
    "pt-PT": "pt-PT", "ro": "ro", "ru": "ru", "hr": "hr", "sk": "sk", "sv": "sv",
    "th": "th", "tr": "tr", "uk": "uk", "sl": "sl", "et": "et", "lv": "lv", "lt": "lt",
    "hi": "hi", "kk": "kk", "sr-Latn": "sr-Latn", "zh-CN": "zh-CN", "zh-TW": "zh-TW",
    "zh-HK": "zh-HK", "en-GB": "en", "en-AU": "en", "en-CA": "en", "en-NZ": "en",
    "en-IE": "en", "en-ZA": "en", "en-IN": "en", "en-SG": "en", "en-PH": "en",
    "de-CH": "de", "de-AT": "de", "de-LU": "de", "de-LI": "de", "fr-BE": "fr",
    "fr-CA": "fr", "fr-CH": "fr", "fr-LU": "fr", "fr-MC": "fr", "es-trad": "es",
    "es-MX": "es", "es-AR": "es", "es-CO": "es", "es-CL": "es", "es-PE": "es",
    "es-VE": "es", "es-US": "en", "it-CH": "it", "nl-BE": "nl", "sv-FI": "sv",
    "ro-MD": "en", "ru-MD": "en", "ar-EG": "ar", "ar-MA": "ar", "ar-AE": "ar",
    "ar-IQ": "ar", "zh-SG": "zh-CN", "zh-MO": "zh-HK", "hr-BA": "en", "sr-Cyrl": "ru",
    "sr-Latn-RS": "en", "sr-Cyrl-RS": "en", "bs": "en", "nn": "nb", "az": "en",
    "az-Cyrl": "ru", "uz": "en", "uz-Cyrl": "ru", "ms-BN": "en", "af": "en", "am": "en",
    "as": "en", "ba": "en", "be": "ru", "bn": "en", "bo": "en", "br": "en", "co": "en",
    "cy": "en", "dv": "en", "eu": "es", "fa": "en", "fil": "en", "fo": "da", "fy": "en",
    "ga": "en", "gd": "en", "gl": "en", "gsw": "en", "gu": "en", "ha": "en", "hsb": "en",
    "hy": "en", "id": "en", "ig": "en", "is": "en", "iu": "en", "ka": "en", "kl": "en",
    "km": "en", "kn": "en", "kok": "en", "ky": "en", "lb": "en", "lo": "en", "mi": "en",
    "mk": "en", "ml": "en", "mn": "en", "mr": "hi", "ms": "en", "mt": "en", "ne": "en",
    "oc": "en", "or": "en", "pa": "en", "ps": "en", "rm": "en", "rw": "en", "sa": "en",
    "sah": "en", "se": "en", "si": "en", "sq": "en", "sw": "en", "syr": "en", "ta": "en",
    "te": "en", "tg": "en", "tk": "en", "tn": "en", "tt": "ru", "ug": "en", "ur": "en",
    "vi": "en", "wo": "en", "xh": "en", "yo": "en", "zu": "en",
}

_BY_LCID = {v: k for k, v in reversed(list(LCIDS.items()))}


def lcid(language: str | int) -> int:
    """LCID for a code ('nl' -> 0x0413). Numbers pass through."""
    if isinstance(language, int):
        return language
    code = ALIASES.get(language, language)
    if code not in LCIDS:
        raise ValueError(f"Unknown language {language!r}; see get_languages('all') "
                         "or pass an LCID number")
    return LCIDS[code]


def code(lcid_value: int) -> str | int:
    """Code for an LCID (0x0413 -> 'nl'); the number itself if unknown."""
    return _BY_LCID.get(lcid_value, lcid_value)


def get_languages(kind: str = "supported") -> list[str] | dict[str, str]:
    """'supported': codes the phone really has. 'mappings': {code: what the phone uses
    instead}. 'all': every code this library accepts."""
    if kind == "supported":
        return sorted(c for c, u in USES.items() if c == u)
    if kind == "mappings":
        return {c: u for c, u in sorted(USES.items()) if c != u}
    if kind == "all":
        return sorted(set(LCIDS) | set(ALIASES))
    raise ValueError("kind must be 'supported', 'mappings' or 'all'")
