# filepath: app/codes.py
# I codici delle due serie Meteoblue non sono intercambiabili.
WMO = {
    0: ("Sereno", "clear"),
    1: ("Poco nuvoloso", "partly_cloudy"),
    2: ("Parzialmente nuvoloso", "partly_cloudy"),
    3: ("Coperto", "cloudy"),
    45: ("Nebbia", "fog"),
    48: ("Nebbia con brina", "fog"),
    51: ("Pioviggine debole", "drizzle"),
    53: ("Pioviggine", "drizzle"),
    55: ("Pioviggine intensa", "drizzle"),
    56: ("Pioviggine gelata debole", "drizzle"),
    57: ("Pioviggine gelata", "drizzle"),
    61: ("Pioggia debole", "rain"),
    63: ("Pioggia moderata", "rain"),
    65: ("Pioggia forte", "heavy_rain"),
    66: ("Pioggia gelata debole", "rain"),
    67: ("Pioggia gelata intensa", "heavy_rain"),
    71: ("Neve debole", "snow"),
    73: ("Neve moderata", "snow"),
    75: ("Neve intensa", "snow"),
    77: ("Nevischio", "snow"),
    80: ("Rovesci deboli", "rain"),
    81: ("Rovesci", "rain"),
    82: ("Rovesci violenti", "heavy_rain"),
    85: ("Rovesci di neve", "snow"),
    86: ("Rovesci di neve intensa", "snow"),
    95: ("Temporale", "thunderstorm"),
    96: ("Temporale con grandine", "thunderstorm"),
    99: ("Temporale con forte grandinata", "thunderstorm"),
}

MB_DAY = {
    1: ("Sereno", "clear"),
    2: ("Poco nuvoloso", "partly_cloudy"),
    3: ("Parzialmente nuvoloso", "partly_cloudy"),
    4: ("Coperto", "cloudy"),
    5: ("Nebbia", "fog"),
    6: ("Coperto con pioggia", "rain"),
    7: ("Variabile con rovesci", "rain"),
    8: ("Rovesci e probabili temporali", "thunderstorm"),
    9: ("Coperto con neve", "snow"),
    10: ("Variabile con rovesci nevosi", "snow"),
    11: ("Molto nuvoloso con pioggia e neve", "sleet"),
    12: ("Coperto con piogge sporadiche", "rain"),
    13: ("Coperto con neve a tratti", "snow"),
    14: ("Molto nuvoloso con pioggia", "rain"),
    15: ("Molto nuvoloso con neve", "snow"),
    16: ("Molto nuvoloso con pioggia a tratti", "rain"),
    17: ("Molto nuvoloso con neve a tratti", "snow"),
    20: ("Molto nuvoloso", "cloudy"),
    21: ("Poco nuvoloso, possibili temporali locali", "thunderstorm"),
    22: ("Parzialmente nuvoloso, temporali isolati possibili", "thunderstorm"),
    23: ("Variabile con possibili rovesci e temporali", "thunderstorm"),
    24: ("Nuvoloso con temporali e forti rovesci", "thunderstorm"),
    25: ("Molto nuvoloso con rovesci e temporali", "thunderstorm"),
}

MB_HOUR = {}
for start, label, icon in [
    (1, "Sereno", "clear"),
    (4, "Poche nubi basse", "partly_cloudy"),
    (7, "Parzialmente nuvoloso", "partly_cloudy"),
    (10, "Variabile, possibili nubi temporalesche", "partly_cloudy"),
    (13, "Sereno con foschia", "clear"),
    (16, "Nebbia o strati bassi", "fog"),
    (19, "Molto nuvoloso", "cloudy"),
]:
    for offset, suffix in enumerate(["", " e pochi cirri", " e cirri"]):
        MB_HOUR[start + offset] = (label + suffix, icon)
MB_HOUR.update(
    {
        22: ("Coperto", "cloudy"),
        23: ("Coperto con pioggia", "rain"),
        24: ("Coperto con neve", "snow"),
        25: ("Coperto con forte pioggia", "heavy_rain"),
        26: ("Coperto con forte neve", "snow"),
        27: ("Pioggia e probabili temporali", "thunderstorm"),
        28: ("Pioggia debole e probabili temporali", "thunderstorm"),
        29: ("Bufera di neve", "snow"),
        30: ("Forte pioggia e probabili temporali", "thunderstorm"),
        31: ("Variabile con rovesci", "rain"),
        32: ("Variabile con rovesci nevosi", "snow"),
        33: ("Coperto con pioggia debole", "rain"),
        34: ("Coperto con neve debole", "snow"),
        35: ("Coperto con pioggia e neve", "sleet"),
    }
)


def describe(code, table=WMO):
    label, icon = table.get(code, (None, None))
    return dict(code=code, label=label, icon=icon)
