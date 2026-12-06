#!/usr/bin/env python
"""Unit tests for helpers/pricehelpers.py"""
from unittest import mock

import requests

from helpers.pricehelpers import get_btc_price


def _response(json_data, status_code=200):
    response = mock.Mock()
    response.status_code = status_code
    response.json.return_value = json_data
    if status_code >= 400:
        response.raise_for_status.side_effect = requests.HTTPError(f'{status_code} error')
    return response


class TestGetBtcPrice:
    """Tests for get_btc_price"""

    @mock.patch('helpers.pricehelpers.requests.get')
    def test_returns_price_as_float(self, mock_get):
        """Test that the spot amount is returned as a float for the requested currency."""
        mock_get.return_value = _response({'data': {'amount': '45000.50', 'base': 'BTC', 'currency': 'EUR'}})

        assert get_btc_price('eur') == 45000.50
        assert mock_get.call_args.kwargs['url'] == 'https://api.coinbase.com/v2/prices/BTC-EUR/spot'

    @mock.patch('helpers.pricehelpers.requests.get')
    def test_http_error_returns_none(self, mock_get):
        """Test that an HTTP error (e.g. unknown currency) returns None."""
        mock_get.return_value = _response({'errors': [{'id': 'not_found'}]}, status_code=404)

        assert get_btc_price('XXX') is None

    @mock.patch('helpers.pricehelpers.requests.get')
    def test_network_error_returns_none(self, mock_get):
        """Test that a network error returns None."""
        mock_get.side_effect = requests.ConnectionError('no route')

        assert get_btc_price('USD') is None

    @mock.patch('helpers.pricehelpers.requests.get')
    def test_unexpected_json_returns_none(self, mock_get):
        """Test that a response without data.amount returns None."""
        mock_get.return_value = _response({'unexpected': True})

        assert get_btc_price('USD') is None

    @mock.patch('helpers.pricehelpers.requests.get')
    def test_zero_price_returns_none(self, mock_get):
        """Test that a zero price is rejected."""
        mock_get.return_value = _response({'data': {'amount': '0', 'base': 'BTC', 'currency': 'USD'}})

        assert get_btc_price('USD') is None
