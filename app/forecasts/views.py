"""Viewset for displaying forecasts, and fetching point forecast data is lat,lon are specified"""

import logging
from datetime import UTC
from json import JSONDecodeError
from math import isfinite

from rest_framework import viewsets
from rest_framework.exceptions import APIException, NotFound, ParseError
from rest_framework.response import Response

from forecasts.forecasts import forecast_list
from forecasts.serializers import ForecastSerializer

logger = logging.getLogger(__name__)


def _parse_coordinate(params, name):
    detail = f"`{name}` must be a number."
    try:
        value = float(params[name])
    except ValueError:
        raise ParseError(detail=detail) from None
    if not isfinite(value):
        raise ParseError(detail=detail)
    return value


class ForecastViewSet(viewsets.ViewSet):
    """A viewset for forecasts"""

    def list(self, request):
        """List all forecasts"""
        serializer = ForecastSerializer(forecast_list, many=True)
        return Response(serializer.data)

    def retrieve(self, request, pk=None):  # pylint: disable=no-self-use
        """Display a detail endpoint with point forecast information if lat, lon are given"""
        filtered = [forecast for forecast in forecast_list if forecast.slug == pk]
        try:
            forecast = filtered[0]
        except IndexError:
            logger.warning(f"Unknown forecast slug: {pk}")
            raise NotFound(detail=f"Unknown forecast slug: {pk}") from None
        seralizer = ForecastSerializer(forecast)
        data = seralizer.data

        if "lat" in request.query_params:
            lat = _parse_coordinate(request.query_params, "lat")
            data["latitude"] = lat
        else:
            data["latitude"] = "`lat` parameter not specified"

        if "lon" in request.query_params:
            lon = _parse_coordinate(request.query_params, "lon")
            data["longitude"] = lon
        else:
            data["longitude"] = "`lon` parameter not specified"

        if "lat" in request.query_params and "lon" in request.query_params:
            try:
                time_series = forecast.point_forecast(lat, lon)
            except JSONDecodeError as error:
                logger.error(
                    f"Error retrieving dataset due to a JSON decode error: {error}",
                    exc_info=True,
                )
                raise APIException(
                    detail=f"Error retrieving dataset for forecast slug: {pk}",
                ) from None
            except ConnectionError as error:
                if "Connection timed out" in str(error):
                    logger.info(f"Upstream forecast timed out: {error}")
                    raise APIException(
                        detail=f"Upstream forecast source timed out for forecast: {pk}",
                    ) from None

                logger.error(
                    f"ConnectionError (probably a timeout): {error}",
                    exc_info=True,
                )
                raise APIException(
                    detail=f"Error retrieving dataset for forecast slug: {pk}",
                ) from None

            data["time_series"] = [
                {"time": time.replace(tzinfo=UTC), "reading": reading}
                for time, reading in time_series
            ]

        else:
            data["time_series"] = "No `lat` and/or `lon` parameter specified"

        return Response(data)
