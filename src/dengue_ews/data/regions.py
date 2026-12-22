"""Regions of the regional (2023 onwards) data set and the weather points that stand for them.

Populations are from the 7th Population and Housing Census 2023 (Pakistan Bureau of Statistics).
Provincial figures outside Sindh are the census shares of 241,499,431 people, because the
national report states them as percentages; they are used only for cases per 100,000 people.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

# model: tested forecast. trial: complete series with very few cases, so the same model is run
# but was no better than expecting no cases. reference: too many missing reports for a forecast;
# the last reported season is shown instead.
Basis = Literal["model", "trial", "reference"]


@dataclass(frozen=True)
class WeatherPoint:
    """Place whose daily weather is downloaded."""

    code: str
    name: str
    lat: float
    lon: float


@dataclass(frozen=True)
class RegionSpec:
    """Region with its bulletin column, population and weather points."""

    code: str
    name: str
    province: str
    population: int
    weather: tuple[str, ...]
    basis: Basis

    @property
    def forecast(self) -> bool:
        """Whether the model can be run for this region."""
        return self.basis != "reference"


WEATHER_POINTS: dict[str, WeatherPoint] = {
    p.code: p
    for p in (
        WeatherPoint("karachi", "Karachi", 24.86, 67.01),
        WeatherPoint("hyderabad", "Hyderabad", 25.39, 68.37),
        WeatherPoint("peshawar", "Peshawar", 34.01, 71.58),
        WeatherPoint("turbat", "Turbat", 26.00, 63.05),
        WeatherPoint("lahore", "Lahore", 31.55, 74.34),
        WeatherPoint("islamabad", "Islamabad", 33.68, 73.05),
    )
}

NATIONAL_POPULATION = 241_499_431

REGIONS: dict[str, RegionSpec] = {
    r.code: r
    for r in (
        RegionSpec("sindh", "Sindh", "Sindh", 55_696_147, ("karachi", "hyderabad"), "model"),
        RegionSpec(
            "kp",
            "Khyber Pakhtunkhwa",
            "Khyber Pakhtunkhwa",
            round(0.1692 * NATIONAL_POPULATION),
            ("peshawar",),
            "model",
        ),
        RegionSpec(
            "balochistan",
            "Balochistan",
            "Balochistan",
            round(0.0617 * NATIONAL_POPULATION),
            ("turbat",),
            "model",
        ),
        RegionSpec(
            "punjab",
            "Punjab",
            "Punjab",
            round(0.5287 * NATIONAL_POPULATION),
            ("lahore",),
            "reference",
        ),
        RegionSpec(
            "islamabad",
            "Islamabad",
            "Islamabad",
            round(0.0098 * NATIONAL_POPULATION),
            ("islamabad",),
            "trial",
        ),
    )
}
KARACHI_POPULATION = 20_382_881

# Bulletin district names that differ from the names in the boundary file. Two bulletin
# districts can share one shape: the boundary file predates the split of Keamari from Karachi
# West and has one shape for Kurram.
DISTRICT_SHAPES: dict[str, str] = {
    "Battagram": "Batagram",
    "D.I. Khan": "D. I. Khan",
    "Kamber": "Kambar Shahdad Kot",
    "Karachi Central": "Central Karachi",
    "Karachi East": "East Karachi",
    "Karachi Keamari": "West Karachi",
    "Karachi Korangi": "Korangi Karachi",
    "Karachi Malir": "Malir Karachi",
    "Karachi South": "South Karachi",
    "Karachi West": "West Karachi",
    "Kolai Palas": "Kolai Palas Kohistan",
    "L & C Kurram": "Kurram",
    "Mirpurkhas": "Mirpur Khas",
    "Naushero Feroze": "Naushahro Feroze",
    "Shaheed Benazirabad": "Shaheed Benazir Abad",
    "South Waziristan (Lower)": "South Waziristan Lower",
    "South Waziristan (Upper)": "South Waziristan Upper",
    "Umerkot": "Umer Kot",
    "Upper Kurram": "Kurram",
}
