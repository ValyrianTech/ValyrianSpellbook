#!/usr/bin/env python
"""Authentication helpers for verifying API requests."""

import base64
import configparser
import hashlib
import hmac
import os
import secrets
import string
import tempfile
import threading
import time

import simplejson

from helpers.jsonhelpers import load_from_json_file, save_to_json_file
from helpers.loghelpers import LOG

PROGRAM_DIR = os.path.abspath(os.path.dirname(__file__))
API_KEYS_FILE = os.path.join(PROGRAM_DIR, 'json', 'private', 'api_keys.json')
LAST_NONCES_FILE = os.path.join(PROGRAM_DIR, 'json', 'private', 'last_nonces.json')
CONFIGURATION_FILE = os.path.join(PROGRAM_DIR, 'configuration', 'spellbook.conf')
_API_KEY_ALPHABET = string.ascii_letters + string.digits
LAST_NONCES: dict[str, int] = {}
_NONCE_LOCK = threading.Lock()
_NONCE_GEN_LOCK = threading.Lock()
_LAST_GENERATED_NONCE = 0


class AuthenticationStatus:
    """Authentication helpers for verifying API requests."""
    OK = 'OK'
    INVALID_API_KEY = 'Invalid API key'
    NO_API_KEY = 'No API key supplied'
    INVALID_SIGNATURE = 'Invalid signature'
    NO_SIGNATURE = 'No signature supplied'
    INVALID_JSON_FILE = 'Invalid json file'
    NO_NONCE = 'No nonce supplied'
    INVALID_NONCE = 'Invalid nonce'


def initialize_api_keys_file():
    """
    Initialize the api_keys.json file with a new random api key and secret for the admin
    """
    # Check to make sure the directory exists
    api_keys_dir = os.path.dirname(API_KEYS_FILE)
    if not os.path.isdir(api_keys_dir):
        os.makedirs(api_keys_dir)

    # Create a cryptographically secure random 32-character string of letters and digits for the api_key and api_secret pair
    api_key = ''.join(secrets.choice(_API_KEY_ALPHABET) for _ in range(32))
    api_secret = ''.join(secrets.choice(_API_KEY_ALPHABET) for _ in range(32))

    data = {api_key: {'secret': api_secret,
                      'permissions': 'all'}}

    save_to_json_file(API_KEYS_FILE, data)

    # Load the configuration file
    config = configparser.ConfigParser()
    config.read(CONFIGURATION_FILE)

    # Set the api key and secret in the configuration file
    config.set('Authentication', 'key', api_key)
    config.set('Authentication', 'secret', api_secret)

    # Write the updated configuration back to the file
    with open(CONFIGURATION_FILE, 'w') as configfile:
        config.write(configfile)


def load_last_nonces():
    """
    Load the last seen nonces from the json file into the in-memory LAST_NONCES dict.
    If the file is missing, log a DEBUG message and persist the current in-memory
    LAST_NONCES via save_last_nonces() (normally empty on first run/import, but it may
    contain previously-recorded nonces if load is invoked later). If the file contains a
    dict, merge it into LAST_NONCES. Only an OSError (or a non-dict payload) leaves
    LAST_NONCES unchanged.
    """
    try:
        data = load_from_json_file(LAST_NONCES_FILE)
    except FileNotFoundError:
        # No nonce file yet. Persist the current in-memory store as-is so we
        # don't log this every time a process starts.
        LOG.debug(f'No last nonces file at {LAST_NONCES_FILE}; persisting current in-memory nonce store.')
        save_last_nonces()
        return
    except OSError as ex:
        LOG.error(f'Failed to load last nonces from {LAST_NONCES_FILE}: {ex}')
        return
    if isinstance(data, dict):
        LAST_NONCES.update(data)


def save_last_nonces():
    """Persist the in-memory LAST_NONCES dict to the json file atomically."""
    last_nonces_dir = os.path.dirname(LAST_NONCES_FILE)
    if not os.path.isdir(last_nonces_dir):
        os.makedirs(last_nonces_dir)

    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', dir=last_nonces_dir, delete=False) as tmp_file:
            tmp_path = tmp_file.name
            simplejson.dump(LAST_NONCES, tmp_file, indent=4, sort_keys=True)
            tmp_file.flush()
            os.fsync(tmp_file.fileno())
        os.replace(tmp_path, LAST_NONCES_FILE)
    except (ValueError, KeyError, TypeError, OSError) as ex:
        LOG.error(f'Failed to save data to json file {LAST_NONCES_FILE}: {ex}')
        if tmp_path is not None and os.path.exists(tmp_path):
            os.remove(tmp_path)


def hash_message(data, nonce):
    """
    Get the SHA512 hash of the nonce and the data in json format (sorted keys and 2 spaces indentation)

    :param data: A dict containing the data to be send as json in a http request
    :param nonce: An integer
    :return: A SHA512 hash
    """
    message = str(nonce) + simplejson.dumps(data, sort_keys=True, indent=2)
    return hashlib.sha512(message.encode('utf-8')).digest()


def signature(data, nonce, secret):
    """
    Sign the nonce and data with a shared secret and return the signature

    :param data: A dict containing the data to be send as json in a http request
    :param nonce: An integer
    :param secret: A string containing the shared secret (lenght must be a multiple of 4)
    :return: A signature for the data and nonce
    """
    if len(secret) % 4 != 0:
        raise ValueError('The secret must be a string with a length of a multiple of 4!')

    return base64.b64encode(hmac.new(base64.b64decode(secret), hash_message(data, nonce), hashlib.sha512).digest()).decode()


def next_nonce():
    """
    Return a nonce that is strictly greater than any previously returned by this process.

    Combines a wall-clock nanosecond value with a per-process monotonic counter so that
    rapid successive or concurrent calls never collide or go backwards. The server
    enforces a strictly increasing nonce per API key, so every client sharing a key must
    generate nonces in the same unit (nanoseconds).

    :return: An integer nonce
    """
    global _LAST_GENERATED_NONCE
    with _NONCE_GEN_LOCK:
        _LAST_GENERATED_NONCE = max(_LAST_GENERATED_NONCE + 1, time.time_ns())
        return _LAST_GENERATED_NONCE


def check_authentication(headers, data):
    """
    Checks if the headers contain valid authentication information
    This must include the following headers:
    - API_Key: an identifier for the account
    - API_Sign: a signature
    - API_Nonce: an integer, each request must have a nonce that is higher than the nonce of the previous request

    :param headers: The headers of the http request
    :param data: The json data of the http request
    :return: An AuthenticationStatus
    """
    api_keys = load_from_json_file(API_KEYS_FILE)
    if api_keys is None:
        return AuthenticationStatus.INVALID_JSON_FILE

    if 'API_Key' not in headers:
        return AuthenticationStatus.NO_API_KEY

    if 'API_Sign' not in headers:
        return AuthenticationStatus.NO_SIGNATURE

    if 'API_Nonce' not in headers:
        return AuthenticationStatus.NO_NONCE

    api_key = headers['API_Key']
    if api_key not in api_keys or 'secret' not in api_keys[api_key]:
        return AuthenticationStatus.INVALID_API_KEY

    try:
        nonce = int(headers['API_Nonce'])
    except (ValueError, KeyError, TypeError, OSError):
        return AuthenticationStatus.INVALID_NONCE

    # Verify the signature first so an invalid signature can never poison the nonce store
    if not hmac.compare_digest(headers['API_Sign'], signature(data, nonce, api_keys[api_key]['secret'])):
        return AuthenticationStatus.INVALID_SIGNATURE

    # The nonce read-modify-write must be atomic to be safe under a threaded server
    with _NONCE_LOCK:
        if api_key in LAST_NONCES and LAST_NONCES[api_key] >= nonce:
            return AuthenticationStatus.INVALID_NONCE

        LAST_NONCES[api_key] = nonce
        save_last_nonces()

    return AuthenticationStatus.OK


load_last_nonces()
