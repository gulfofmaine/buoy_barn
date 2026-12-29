from http import HTTPStatus
from unittest.mock import patch

import pytest

from deployments.tests.vcr import my_vcr
from forecasts.forecasts import forecast_list


@pytest.mark.parametrize(
    ("name", "value"),
    [("lat", "abc"), ("lon", ""), ("lat", "NaN"), ("lon", "inf")],
)
def test_invalid_coordinate_returns_bad_request(client, name, value):
    forecast = forecast_list[0]
    params = {"lat": "43.7148", "lon": "-69.3578", name: value}

    with patch.object(forecast, "point_forecast", return_value=[]) as point_forecast:
        response = client.get(f"/api/forecasts/{forecast.slug}/", params)

    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert response.json() == {"detail": f"`{name}` must be a number."}
    point_forecast.assert_not_called()


@my_vcr.use_cassette("test_forecasts_api.yaml")
def test_forecasts_api(client):
    for forecast in forecast_list:
        print(forecast.slug)
        url = f"/api/forecasts/{forecast.slug}/?lat=43.7148&lon=-69.3578"
        response = client.get(url, format="json")

        for key in (
            "slug",
            "forecast_type",
            "name",
            "description",
            "source_url",
            "point_forecast",
            "units",
            "latitude",
            "longitude",
            "time_series",
        ):
            assert key in response.data

        assert "Z" in response.json()["time_series"][0]["time"]
