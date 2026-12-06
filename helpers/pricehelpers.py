#!/usr/bin/env python
"""Helpers to look up the current BTC price in a fiat currency."""
import requests

from helpers.http_helpers import DEFAULT_HTTP_TIMEOUT
from helpers.loghelpers import LOG

COINBASE_SPOT_PRICE_URL = 'https://api.coinbase.com/v2/prices/BTC-{currency}/spot'


def get_btc_price(currency):
    """
    Get the current price of 1 BTC in the given fiat currency from Coinbase's public spot price endpoint.

    :param currency: ISO 4217 currency code, for example 'USD' or 'EUR'
    :return: The price as a float, or None if it could not be retrieved
    """
    url = COINBASE_SPOT_PRICE_URL.format(currency=currency.upper())
    LOG.info(f'GET {url}')
    try:
        r = requests.get(url=url, timeout=DEFAULT_HTTP_TIMEOUT)
        r.raise_for_status()
        price = float(r.json()['data']['amount'])
    except (requests.RequestException, ValueError, KeyError, TypeError) as ex:
        LOG.error(f'Unable to retrieve BTC{currency} price from Coinbase: {ex}')
        return None

    if price <= 0:
        LOG.error(f'Coinbase returned a BTC{currency} price of {price}')
        return None

    return price
