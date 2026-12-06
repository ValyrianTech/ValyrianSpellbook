#!/usr/bin/env python3
"""REST API server for the Valyrian Spellbook built on Bottle."""

import argparse
import io
import logging
import os
import subprocess
import sys
import tempfile
import time
import traceback
import uuid
from configparser import ConfigParser
from datetime import datetime, timezone
from functools import wraps
from logging.handlers import RotatingFileHandler

import magic
from bottle import (
    BaseRequest,
    Bottle,
    HTTPResponse,
    ServerAdapter,
    request,
    response,
    server_names,
    static_file,
)

from authentication import initialize_api_keys_file
from data.data import (
    balance,
    block_by_hash,
    block_by_height,
    delete_explorer,
    get_explorer_config,
    get_explorers,
    latest_block,
    prime_input_address,
    save_explorer,
    transaction,
    transactions,
    utxos,
)
from decorators import authentication_required, output_json, use_explorer
from helpers.actionhelpers import (
    delete_action,
    get_action_config,
    get_actions,
    get_reveal,
    redact_action_config,
    run_action,
    save_action,
)
from helpers.configurationhelpers import (
    get_allowed_extensions,
    get_allowed_extensions_transcribe,
    get_cors_allowed_origins,
    get_enable_ssl,
    get_enable_transcribe,
    get_enable_uploads,
    get_enable_wallet,
    get_host,
    get_mail_on_exception,
    get_max_file_size,
    get_max_file_size_transcribe,
    get_model_size_transcribe,
    get_notification_email,
    get_port,
    get_ssl_certificate,
    get_ssl_certificate_chain,
    get_ssl_private_key,
    get_uploads_dir,
    what_is_my_ip,
)
from helpers.hotwallethelpers import get_hot_wallet
from helpers.llmhelpers import delete_llm, get_llm_config, load_llms, save_llm_config
from helpers.loghelpers import LOG, REQUESTS_LOG, get_logs
from helpers.mailhelpers import sendmail
from helpers.qrhelpers import generate_qr

# SENSITIVE_KEYS and REDACTED_VALUE are re-exported here for backwards
# compatibility (and so tests can import them from this module). They live in
# helpers.redaction so that spellbookserver and helpers.actionhelpers share a
# single, non-drifting sensitive-key list.
from helpers.redaction import REDACTED_VALUE, SENSITIVE_KEYS  # noqa: F401
from helpers.redaction import redact as _redact
from helpers.triggerhelpers import (
    activate_trigger,
    check_triggers,
    delete_trigger,
    file_download,
    get_trigger_config,
    get_triggers,
    http_delete_request,
    http_get_request,
    http_options_request,
    http_post_request,
    save_trigger,
    sign_message,
    verify_signed_message,
)
from inputs.inputs import get_profile, get_sil, get_sul
from linker.linker import get_lal, get_lbl, get_lrl, get_lsl
from randomaddress.randomaddress import (
    random_address_from_lbl,
    random_address_from_lrl,
    random_address_from_lsl,
    random_address_from_sil,
)
from validators.validators import valid_xpub

BaseRequest.MEMFILE_MAX = 10 * 1024 * 1024  # 10MB — override default 100KB for large AddMessage payloads

# Make sure the current working directory is correct
PROGRAM_DIR = os.path.abspath(os.path.dirname(__file__))
os.chdir(PROGRAM_DIR)

# Only load the WhisperModel if transcribe endpoint is enabled
if get_enable_transcribe() is True:
    from faster_whisper import WhisperModel

    model_size_or_path = get_model_size_transcribe()
    model_size_or_path = model_size_or_path.replace('$programdir$', PROGRAM_DIR)
    LOG.info(f'Loading WhisperModel with model_size_or_path: {model_size_or_path}')
    WHISPER_MODEL = WhisperModel(model_size_or_path=model_size_or_path, device="cpu", compute_type="int8")

REDACTED_HEADERS = {'api-key', 'api-sign', 'api-nonce', 'authorization', 'cookie'}


def _is_redacted_header(name):
    """Return True if a request header name is a sensitive header to redact.

    Bottle/WSGI normalize header names via WSGIHeaderDict (underscores become
    hyphens and names are title-cased), so matching must normalize both sides.
    """
    return name.lower().replace('_', '-') in REDACTED_HEADERS


def _redact_explorers(explorers):
    """Return a redacted copy of the explorer data returned by the data layer.

    ``data.get_explorers`` returns a list of explorer-id strings (no secrets),
    while ``data.get_explorer_config`` returns a single explorer config dict that
    may contain an ``api_key``.  Both shapes are handled here so the redaction is
    correct regardless of which one is passed in.
    """
    if isinstance(explorers, dict):
        return _redact(explorers)
    if isinstance(explorers, list):
        return [
            _redact(item) if isinstance(item, dict) else item
            for item in explorers
        ]
    return explorers


def _require_json_field(name, cast=None):
    """Return a required field from the JSON request body, optionally cast.

    Raises ValueError when the JSON body is missing/not an object or when the
    required field is absent. Any exception raised by ``cast`` (e.g. ValueError
    from ``int('abc')``) propagates unchanged.
    """
    data = request.json
    if not isinstance(data, dict) or name not in data:
        raise ValueError(f'Missing required field: {name}')
    value = data[name]
    return cast(value) if cast else value


def _require_xpub_field():
    """Return a validated xpub from the JSON request body.

    Raises ValueError when the field is missing or when the value is not a
    valid extended public key (see ``validators.validators.valid_xpub``).
    """
    xpub = _require_json_field('xpub')
    if not valid_xpub(xpub):
        raise ValueError('Invalid xpub')
    return xpub


def enable_cors(fn):
    """Decorator that adds CORS headers to a route's response."""
    @wraps(fn)
    def _enable_cors(*args, **kwargs):
        """ enable cors endpoint."""
        headers = getattr(request, 'headers', None)
        origin = headers.get('Origin') if headers else None

        allowed_origins = get_cors_allowed_origins()

        if origin and origin in allowed_origins:
            response.headers['Access-Control-Allow-Origin'] = origin
            response.headers['Vary'] = 'Origin'
        else:
            response.headers.pop('Access-Control-Allow-Origin', None)

        response.headers['Access-Control-Allow-Methods'] = 'GET, POST, PUT, DELETE, OPTIONS, HEAD'
        response.headers['Access-Control-Allow-Headers'] = 'Origin, Accept, Content-Type, X-Requested-With, X-CSRF-Token, Authorization'

        result = fn(*args, **kwargs)

        # Bottle applies a returned HTTPResponse's own headers/status to the
        # response (replacing the ones set above), so propagate the CORS headers
        # onto the HTTPResponse so they survive for preflight/error responses.
        if isinstance(result, HTTPResponse):
            if origin and origin in allowed_origins:
                result.headers['Access-Control-Allow-Origin'] = origin
                result.headers['Vary'] = 'Origin'
            result.headers['Access-Control-Allow-Methods'] = 'GET, POST, PUT, DELETE, OPTIONS, HEAD'
            result.headers['Access-Control-Allow-Headers'] = 'Origin, Accept, Content-Type, X-Requested-With, X-CSRF-Token, Authorization'

        return result

    return _enable_cors


def cors_preflight_response():
    """Return a 204 response for CORS OPTIONS preflight requests."""
    return HTTPResponse(status=204)


class SSLWebServer(ServerAdapter):
    """
    CherryPy web server with SSL support.
    """

    def run(self, handler):
        """
        Runs a CherryPy Server using the SSL certificate.
        """
        from cheroot.ssl.builtin import BuiltinSSLAdapter
        from cheroot.wsgi import Server as CherryPyWSGIServer

        server = CherryPyWSGIServer((self.host, self.port), handler)

        server.ssl_adapter = BuiltinSSLAdapter(
            certificate=get_ssl_certificate(),
            private_key=get_ssl_private_key(),
            certificate_chain=get_ssl_certificate_chain() if get_ssl_certificate_chain() != "" else None
        )

        try:
            server.start()
        except (ValueError, KeyError, TypeError, OSError) as ex:
            LOG.error(f'Unable to start SSL server: {ex}')
            server.stop()


server_names['sslwebserver'] = SSLWebServer


class SpellbookRESTAPI(Bottle):
    """REST API server for the Valyrian Spellbook built on Bottle."""
    def __init__(self):
        super().__init__()

        # Initialize variables
        self.host = get_host()
        self.port = get_port()

        # Log the requests to the REST API in a separate file by installing a custom LoggingPlugin
        self.install(self.log_to_logger)

        # Make sure that an api_keys.json file is present, the first time the server is started
        # a new random api key and secret pair will be generated
        if not os.path.isfile('json/private/api_keys.json'):
            LOG.info('Generating new API keys')
            initialize_api_keys_file()

        LOG.info('Starting Bitcoin Spellbook')

        try:
            if get_enable_wallet():
                get_hot_wallet()
        except (ValueError, KeyError, TypeError, OSError) as ex:
            LOG.error(f'Unable to decrypt hot wallet: {ex}')
            sys.exit(1)

        LOG.info('To make the server run in the background: use Control-Z, then use command: bg %1')

        # Initialize the routes for the REST API
        self.route('/', method='GET', callback=self.index)  # on linux this gets requested every minute or so, but not on windows
        self.route('/favicon.ico', method='GET', callback=self.get_favicon)

        # Route for ping, to test if server is online
        self.route('/spellbook/ping', method='GET', callback=self.ping)

        # Routes for managing blockexplorers
        self.route('/spellbook/explorers', method='GET', callback=self.get_explorers)
        self.route(r'/spellbook/explorers/<explorer_id:re:[a-zA-Z0-9_\-.]+>', method='POST', callback=self.save_explorer)
        self.route(r'/spellbook/explorers/<explorer_id:re:[a-zA-Z0-9_\-.]+>', method='GET', callback=self.get_explorer_config)
        self.route(r'/spellbook/explorers/<explorer_id:re:[a-zA-Z0-9_\-.]+>', method='DELETE', callback=self.delete_explorer)

        # Routes for managing LLMs
        self.route('/spellbook/llms', method='GET', callback=self.get_llms)
        self.route('/spellbook/llms', method='OPTIONS', callback=self.get_llms)
        self.route(r'/spellbook/llms/<llm_id:re:[a-zA-Z0-9_\-.:\/]+>', method='POST', callback=self.save_llm_config)
        self.route(r'/spellbook/llms/<llm_id:re:[a-zA-Z0-9_\-.:\/]+>', method='GET', callback=self.get_llm_config)
        self.route(r'/spellbook/llms/<llm_id:re:[a-zA-Z0-9_\-.:\/]+>', method='OPTIONS', callback=self.get_llm_config)
        self.route(r'/spellbook/llms/<llm_id:re:[a-zA-Z0-9_\-.:\/]+>', method='DELETE', callback=self.delete_llm)

        # Routes for retrieving data from the blockchain
        self.route('/spellbook/blocks/latest', method='GET', callback=self.get_latest_block)
        self.route('/spellbook/blocks/<height:int>', method='GET', callback=self.get_block_by_height)
        self.route('/spellbook/blocks/<block_hash:re:[a-f0-9]+>', method='GET', callback=self.get_block_by_hash)

        self.route('/spellbook/transactions/<txid:re:[a-f0-9]+>/prime_input', method='GET', callback=self.get_prime_input_address)
        self.route('/spellbook/transactions/<txid:re:[a-f0-9]+>', method='GET', callback=self.get_transaction)
        self.route('/spellbook/addresses/<address:re:[a-zA-Z0-9]+>/transactions', method='GET', callback=self.get_transactions)
        self.route('/spellbook/addresses/<address:re:[a-zA-Z0-9]+>/balance', method='GET', callback=self.get_balance)
        self.route('/spellbook/addresses/<address:re:[a-zA-Z0-9]+>/utxos', method='GET', callback=self.get_utxos)

        # Routes for Simplified Inputs List (SIL)
        self.route('/spellbook/addresses/<address:re:[a-zA-Z0-9]+>/SIL', method='GET', callback=self.get_sil)

        # Routes for Profile
        self.route('/spellbook/addresses/<address:re:[a-zA-Z0-9]+>/profile', method='GET', callback=self.get_profile)

        # Routes for Simplified UTXO List (SUL)
        self.route('/spellbook/addresses/<address:re:[a-zA-Z0-9]+>/SUL', method='GET', callback=self.get_sul)

        # Routes for Linked Lists
        self.route('/spellbook/addresses/<address:re:[a-zA-Z0-9]+>/LAL', method='GET', callback=self.get_lal)
        self.route('/spellbook/addresses/<address:re:[a-zA-Z0-9]+>/LBL', method='GET', callback=self.get_lbl)
        self.route('/spellbook/addresses/<address:re:[a-zA-Z0-9]+>/LRL', method='GET', callback=self.get_lrl)
        self.route('/spellbook/addresses/<address:re:[a-zA-Z0-9]+>/LSL', method='GET', callback=self.get_lsl)

        # Routes for Random Address
        self.route('/spellbook/addresses/<address:re:[a-zA-Z0-9]+>/random/SIL', method='GET', callback=self.get_random_address_from_sil)
        self.route('/spellbook/addresses/<address:re:[a-zA-Z0-9]+>/random/LBL', method='GET', callback=self.get_random_address_from_lbl)
        self.route('/spellbook/addresses/<address:re:[a-zA-Z0-9]+>/random/LRL', method='GET', callback=self.get_random_address_from_lrl)
        self.route('/spellbook/addresses/<address:re:[a-zA-Z0-9]+>/random/LSL', method='GET', callback=self.get_random_address_from_lsl)

        # Routes for Triggers
        self.route('/spellbook/triggers', method='GET', callback=self.get_triggers)
        self.route(r'/spellbook/triggers/<trigger_id:re:[a-zA-Z0-9_\-.]+>', method='GET', callback=self.get_trigger)
        self.route(r'/spellbook/triggers/<trigger_id:re:[a-zA-Z0-9_\-.]+>', method='POST', callback=self.save_trigger)
        self.route(r'/spellbook/triggers/<trigger_id:re:[a-zA-Z0-9_\-.]+>', method='DELETE', callback=self.delete_trigger)
        self.route(r'/spellbook/triggers/<trigger_id:re:[a-zA-Z0-9_\-.]+>/activate', method='POST', callback=self.activate_trigger)
        self.route(r'/spellbook/triggers/<trigger_id:re:[a-zA-Z0-9_\-.]+>/message', method='POST', callback=self.verify_signed_message)
        self.route(r'/spellbook/triggers/<trigger_id:re:[a-zA-Z0-9_\-.]+>/message', method='OPTIONS', callback=self.cors_preflight)
        self.route(r'/spellbook/triggers/<trigger_id:re:[a-zA-Z0-9_\-.]+>/get', method='GET', callback=self.http_get_request)
        self.route(r'/spellbook/triggers/<trigger_id:re:[a-zA-Z0-9_\-.]+>/get', method='OPTIONS', callback=self.cors_preflight)
        self.route(r'/spellbook/triggers/<trigger_id:re:[a-zA-Z0-9_\-.]+>/post', method='POST', callback=self.http_post_request)
        self.route(r'/spellbook/triggers/<trigger_id:re:[a-zA-Z0-9_\-.]+>/post', method='OPTIONS', callback=self.cors_preflight)
        self.route(r'/spellbook/triggers/<trigger_id:re:[a-zA-Z0-9_\-.]+>/delete', method='DELETE', callback=self.http_delete_request)
        self.route(r'/spellbook/triggers/<trigger_id:re:[a-zA-Z0-9_\-.]+>/delete', method='OPTIONS', callback=self.cors_preflight)
        self.route(r'/spellbook/triggers/<trigger_id:re:[a-zA-Z0-9_\-.]+>/check', method='POST', callback=self.check_trigger)
        self.route('/spellbook/check_triggers', method='POST', callback=self.check_all_triggers)

        # Additional routes for Rest API endpoints
        self.route(r'/api/<trigger_id:re:[a-zA-Z0-9_\-.]+>', method='GET', callback=self.http_get_request)
        self.route(r'/api/<trigger_id:re:[a-zA-Z0-9_\-.]+>', method='OPTIONS', callback=self.http_options_request)
        self.route(r'/api/<trigger_id:re:[a-zA-Z0-9_\-.]+>', method='POST', callback=self.http_post_request)
        self.route(r'/api/<trigger_id:re:[a-zA-Z0-9_\-.]+>', method='DELETE', callback=self.http_delete_request)
        self.route(r'/html/<trigger_id:re:[a-zA-Z0-9_\-.]+>', method='GET', callback=self.html_request)
        self.route(r'/api/<trigger_id:re:[a-zA-Z0-9_\-.]+>/message', method='POST', callback=self.verify_signed_message)
        self.route(r'/api/<trigger_id:re:[a-zA-Z0-9_\-.]+>/message', method='OPTIONS', callback=self.http_options_request)

        self.route('/api/sign_message', method='POST', callback=self.sign_message)

        # Routes for file downloads
        self.route(r'/files/<trigger_id:re:[a-zA-Z0-9_\-.]+>', method='GET', callback=self.file_download)
        self.route(r'/files/<trigger_id:re:[a-zA-Z0-9_\-.]+>', method='OPTIONS', callback=self.cors_preflight)

        # Routes for QR image generation
        self.route('/api/qr', method='GET', callback=self.qr)
        self.route('/api/qr', method='OPTIONS', callback=self.cors_preflight)

        # Routes for Actions
        self.route('/spellbook/actions', method='GET', callback=self.get_actions)
        self.route(r'/spellbook/actions/<action_id:re:[a-zA-Z0-9_\-.]+>', method='GET', callback=self.get_action)
        self.route(r'/spellbook/actions/<action_id:re:[a-zA-Z0-9_\-.]+>', method='POST', callback=self.save_action)
        self.route(r'/spellbook/actions/<action_id:re:[a-zA-Z0-9_\-.]+>', method='DELETE', callback=self.delete_action)
        self.route(r'/spellbook/actions/<action_id:re:[a-zA-Z0-9_\-.]+>/run', method='POST', callback=self.run_action)

        # Routes for retrieving log messages
        self.route('/spellbook/logs/<filter_string>', method='GET', callback=self.get_logs)

        # Routes for RevealSecret actions
        self.route(r'/spellbook/actions/<action_id:re:[a-zA-Z0-9_\-.]+>/reveal', method='POST', callback=self.get_reveal)

        # Routes for uploading files
        self.route('/spellbook/upload', method='POST', callback=self.upload_file)
        self.route('/spellbook/upload', method='OPTIONS', callback=self.cors_preflight)
        self.route('/spellbook/transcribe', method='POST', callback=self.transcribe)
        self.route('/spellbook/transcribe', method='OPTIONS', callback=self.cors_preflight)

        # Check if there are explorers configured, this will also initialize the default explorers on first startup
        if len(get_explorers()) == 0:
            LOG.warning('No block explorers configured!')

        try:
            # start the webserver for the REST API
            if get_enable_ssl() is True:
                self.run(host=self.host, port=self.port, debug=False, server='sslwebserver')
            else:
                self.run(host=self.host, port=self.port, debug=False, server='cheroot')

        except (ValueError, KeyError, TypeError, OSError) as ex:
            LOG.error(f'An exception occurred in the main loop: {ex}')
            error_traceback = traceback.format_exc()
            for line in error_traceback.split('\n'):
                LOG.error(line)

            if get_mail_on_exception() is True:
                variables = {'HOST': get_host(),
                             'TRACEBACK': error_traceback}
                body_template = os.path.join('server_exception')
                sendmail(recipients=get_notification_email(),
                         subject=f'Main loop Exception occurred @ {get_host()}',
                         body_template=body_template,
                         variables=variables)

    def index(self):
        """Serve the main dashboard page."""
        return

    @staticmethod
    def get_favicon():
        """Serve the favicon.ico file."""
        return static_file('favicon.ico', root='.')

    @staticmethod
    def initialize_requests_log(logs_dir):
        """Initialize the requests logging mechanism."""
        # Create a log file for the http requests to the REST API
        logger = logging.getLogger('api_requests')

        file_handler = RotatingFileHandler(os.path.join(logs_dir, 'requests.txt'), maxBytes=10000000, backupCount=5)
        file_handler.setFormatter(logging.Formatter('%(message)s'))
        logger.addHandler(file_handler)

        logger.setLevel(logging.DEBUG)

        return logger

    def log_to_logger(self, fn):
        """Log HTTP requests to the application logger."""
        @wraps(fn)
        def _log_to_logger(*args, **kwargs):
            """ log to logger endpoint."""
            start_time = round(time.time() * 1000)
            request_time = datetime.now(tz=timezone.utc)

            # Log information about the request before it is processed for debugging purposes
            REQUESTS_LOG.info(f'{request_time} | {request.remote_addr} | {request.method} | {request.url}')

            if request.headers is not None:
                for key, value in request.headers.items():
                    if _is_redacted_header(key):
                        value = REDACTED_VALUE
                    REQUESTS_LOG.info('  HEADERS | {}: {}'.format(key, str(value).encode('utf-8')))

            if request.json is not None:
                for key, value in _redact(request.json).items():
                    REQUESTS_LOG.info('  BODY | {}: {}'.format(key, str(value).encode('utf-8')))

            actual_response = response
            try:
                actual_response = fn(*args, **kwargs)
            except (ValueError, KeyError, TypeError, OSError) as ex:
                response.status = 500
                response_status = '500 ' + str(ex)
                LOG.error(f'{request.url} caused an exception: {ex}')
                error_traceback = traceback.format_exc()
                for line in error_traceback.split('\n'):
                    LOG.error(line)

                if get_mail_on_exception() is True:
                    variables = {'HOST': get_host(),
                                 'TRACEBACK': error_traceback}
                    body_template = os.path.join('server_exception')
                    sendmail(recipients=get_notification_email(),
                             subject=f'Exception occurred @ {get_host()}',
                             body_template=body_template,
                             variables=variables)

                actual_response = {'error': 'Internal server error'}

            else:
                response_status = response.status

            end_time = round(time.time() * 1000)
            REQUESTS_LOG.info(f'{request_time} | {request.remote_addr} | {request.method} | {request.url} | {response_status} | {end_time - start_time} ms')
            return actual_response

        return _log_to_logger

    @staticmethod
    @output_json
    def ping():
        """Return a simple pong response for health checks."""
        LOG.info('Pong')
        response.content_type = 'application/json'
        return {'success': True}

    @staticmethod
    @enable_cors
    def cors_preflight(*args, **kwargs):
        """Answer CORS preflight OPTIONS requests for a route with a 204."""
        return cors_preflight_response()

    @staticmethod
    @enable_cors
    @output_json
    def get_llms():
        """Return all configured LLMs as JSON."""
        response.content_type = 'application/json'
        llms = load_llms()
        if llms is not None:
            return [k for k, v in llms.items()]
        else:
            return {'error': 'Unable to retrieve LLMs'}

    @staticmethod
    @enable_cors
    @output_json
    def get_llm_config(llm_id):
        """Return the configuration for a specific LLM."""
        response.content_type = 'application/json'
        llm_config = get_llm_config(llm_id)

        if llm_config is not None:
            # Mask sensitive information like API keys for security
            if 'api_key' in llm_config and llm_config['api_key'] not in ["", None]:
                llm_config['api_key'] = '********'
            return llm_config
        else:
            return {'error': f'No LLM configured with id: {llm_id}'}

    @staticmethod
    @enable_cors
    @output_json
    @authentication_required
    def save_llm_config(llm_id):
        """Save or update an LLM configuration."""
        save_llm_config(llm_id, request.json)

    @staticmethod
    @output_json
    @authentication_required
    def delete_llm(llm_id):
        """Delete an LLM configuration by name."""
        delete_llm(llm_id)

    @staticmethod
    @output_json
    @authentication_required
    def get_explorers():
        """Return all configured blockchain explorers as JSON."""
        response.content_type = 'application/json'
        explorers = get_explorers()
        if explorers is None:
            return {'error': 'Unable to retrieve explorer_ids'}
        return _redact_explorers(explorers)

    @staticmethod
    @authentication_required
    def save_explorer(explorer_id):
        """Save or update a blockchain explorer configuration."""
        save_explorer(explorer_id, request.json)

    @staticmethod
    @output_json
    @authentication_required
    def get_explorer_config(explorer_id):
        """Return the configuration for a specific explorer."""
        response.content_type = 'application/json'
        explorer_config = get_explorer_config(explorer_id)
        if explorer_config is not None:
            return _redact(explorer_config)
        else:
            return {'error': f'No explorer configured with id: {explorer_id}'}

    @staticmethod
    @authentication_required
    def delete_explorer(explorer_id):
        """Delete a blockchain explorer configuration."""
        delete_explorer(explorer_id)

    @staticmethod
    @output_json
    @use_explorer
    def get_latest_block():
        """Return the latest block from the blockchain."""
        response.content_type = 'application/json'
        return latest_block()

    @staticmethod
    @output_json
    @use_explorer
    def get_block_by_height(height):
        """Return a block by its height."""
        response.content_type = 'application/json'
        return block_by_height(height)

    @staticmethod
    @output_json
    @use_explorer
    def get_block_by_hash(block_hash):
        """Return a block by its hash."""
        response.content_type = 'application/json'
        return block_by_hash(block_hash)

    @staticmethod
    @output_json
    @use_explorer
    def get_prime_input_address(txid):
        """Return the prime input address of a transaction."""
        response.content_type = 'application/json'
        return prime_input_address(txid)

    @staticmethod
    @output_json
    @use_explorer
    def get_transaction(txid):
        """Return a single transaction by txid."""
        response.content_type = 'application/json'
        return transaction(txid)

    @staticmethod
    @output_json
    @use_explorer
    def get_transactions(address):
        """Return all transactions for a given address."""
        response.content_type = 'application/json'
        return transactions(address)

    @staticmethod
    @output_json
    @use_explorer
    def get_balance(address):
        """Return the balance for a given address."""
        response.content_type = 'application/json'
        return balance(address)

    @staticmethod
    @output_json
    @use_explorer
    def get_utxos(address):
        """Return unspent transaction outputs for a given address."""
        response.content_type = 'application/json'
        return utxos(address, int(request.query.confirmations))

    @staticmethod
    @output_json
    @use_explorer
    def get_sil(address):
        """Return the Signed Input List (SIL)."""
        response.content_type = 'application/json'
        block_height = _require_json_field('block_height', int)
        return get_sil(address, block_height)

    @staticmethod
    @output_json
    @use_explorer
    def get_profile(address):
        """Return the profile for a given address."""
        response.content_type = 'application/json'
        block_height = _require_json_field('block_height', int)
        return get_profile(address, block_height)

    @staticmethod
    @output_json
    @use_explorer
    def get_sul(address):
        """Return the Signed Unsigned List (SUL)."""
        response.content_type = 'application/json'
        confirmations = _require_json_field('confirmations', int)
        return get_sul(address, confirmations)

    @staticmethod
    @output_json
    @use_explorer
    def get_lal(address):
        """Return the Linked Address List (LAL)."""
        response.content_type = 'application/json'
        block_height = _require_json_field('block_height', int)
        xpub = _require_xpub_field()
        return get_lal(address, xpub, block_height)

    @staticmethod
    @output_json
    @use_explorer
    def get_lbl(address):
        """Return the Linked Block List (LBL)."""
        response.content_type = 'application/json'
        block_height = _require_json_field('block_height', int)
        xpub = _require_xpub_field()
        return get_lbl(address, xpub, block_height)

    @staticmethod
    @output_json
    @use_explorer
    def get_lrl(address):
        """Return the Linked Request List (LRL)."""
        response.content_type = 'application/json'
        block_height = _require_json_field('block_height', int)
        xpub = _require_xpub_field()
        return get_lrl(address, xpub, block_height)

    @staticmethod
    @output_json
    @use_explorer
    def get_lsl(address):
        """Return the Linked Script List (LSL)."""
        response.content_type = 'application/json'
        block_height = _require_json_field('block_height', int)
        xpub = _require_xpub_field()
        return get_lsl(address, xpub, block_height)

    @staticmethod
    @output_json
    @use_explorer
    def get_random_address_from_sil(address):
        """get random address from sil endpoint."""
        response.content_type = 'application/json'
        rng_block_height = _require_json_field('rng_block_height', int)
        sil_block_height = _require_json_field('sil_block_height', int)
        return random_address_from_sil(address=address, sil_block_height=sil_block_height, rng_block_height=rng_block_height)

    @staticmethod
    @output_json
    @use_explorer
    def get_random_address_from_lbl(address):
        """get random address from lbl endpoint."""
        response.content_type = 'application/json'
        rng_block_height = _require_json_field('rng_block_height', int)
        sil_block_height = _require_json_field('sil_block_height', int)
        xpub = _require_xpub_field()
        return random_address_from_lbl(address=address, xpub=xpub, sil_block_height=sil_block_height, rng_block_height=rng_block_height)

    @staticmethod
    @output_json
    @use_explorer
    def get_random_address_from_lrl(address):
        """get random address from lrl endpoint."""
        response.content_type = 'application/json'
        rng_block_height = _require_json_field('rng_block_height', int)
        sil_block_height = _require_json_field('sil_block_height', int)
        xpub = _require_xpub_field()
        return random_address_from_lrl(address=address, xpub=xpub, sil_block_height=sil_block_height, rng_block_height=rng_block_height)

    @staticmethod
    @output_json
    @use_explorer
    def get_random_address_from_lsl(address):
        """get random address from lsl endpoint."""
        response.content_type = 'application/json'
        rng_block_height = _require_json_field('rng_block_height', int)
        sil_block_height = _require_json_field('sil_block_height', int)
        xpub = _require_xpub_field()
        return random_address_from_lsl(address=address, xpub=xpub, sil_block_height=sil_block_height, rng_block_height=rng_block_height)

    @staticmethod
    @output_json
    def get_triggers():
        """Return all configured triggers as JSON."""
        response.content_type = 'application/json'
        triggers = get_triggers()
        if triggers is not None:
            return triggers
        else:
            return {'error': 'Unable to retrieve explorer_ids'}

    @staticmethod
    @output_json
    @authentication_required
    def get_trigger(trigger_id):
        """Return the configuration for a specific trigger."""
        response.content_type = 'application/json'
        trigger_config = get_trigger_config(trigger_id)
        if trigger_config is not None:
            return trigger_config
        else:
            return {'error': f'No trigger configured with id: {trigger_id}'}

    @staticmethod
    @output_json
    @authentication_required
    def save_trigger(trigger_id):
        """Save or update a trigger configuration."""
        response.content_type = 'application/json'
        return save_trigger(trigger_id, **request.json)

    @staticmethod
    @output_json
    @authentication_required
    def delete_trigger(trigger_id):
        """Delete a trigger by ID."""
        response.content_type = 'application/json'
        return delete_trigger(trigger_id)

    @staticmethod
    @output_json
    @authentication_required
    def activate_trigger(trigger_id):
        """Activate a trigger manually."""
        response.content_type = 'application/json'
        return activate_trigger(trigger_id)

    @staticmethod
    @enable_cors
    @output_json
    def verify_signed_message(trigger_id):
        """verify signed message endpoint."""
        response.content_type = 'application/json'
        data = request.json if request.json is not None else {}

        # Also add parameters passed via the query string to the data, if any parameters have the same name then the query string has priority
        query = dict(request.query)
        data.update(query)

        return verify_signed_message(trigger_id, **data)

    @staticmethod
    @output_json
    @authentication_required
    def sign_message():
        """Sign a message with a private key."""
        data = request.json if isinstance(request.json, dict) else {}
        LOG.info('Sign message request received (address=%s)', data.get('address'))
        response.content_type = 'application/json'
        return sign_message(**data)

    @staticmethod
    @enable_cors
    @output_json
    def http_options_request(trigger_id):
        """http options request endpoint."""
        response.content_type = 'application/json'
        data = request.json if request.json is not None else {}

        # Also add parameters passed via the query string to the data, if any parameters have the same name then the query string has priority
        query = dict(request.query)
        data.update(query)

        return http_options_request(trigger_id, **data)

    @staticmethod
    @enable_cors
    @output_json
    def http_get_request(trigger_id):
        """http get request endpoint."""
        response.content_type = 'application/json'
        data = request.json if request.json is not None else {}

        # Also add parameters passed via the query string to the data, if any parameters have the same name then the query string has priority
        query = dict(request.query)
        data.update(query)

        return http_get_request(trigger_id, **data)

    @staticmethod
    @enable_cors
    @output_json
    def http_post_request(trigger_id):
        """http post request endpoint."""
        response.content_type = 'application/json'
        data = request.json if request.json is not None else {}

        # Also add parameters passed via the query string to the data, if any parameters have the same name then the query string has priority
        query = dict(request.query)
        data.update(query)

        return http_post_request(trigger_id, **data)

    @staticmethod
    @enable_cors
    @output_json
    def http_delete_request(trigger_id):
        """http delete request endpoint."""
        response.content_type = 'application/json'
        data = request.json if request.json is not None else {}

        # Also add parameters passed via the query string to the data, if any parameters have the same name then the query string has priority
        query = dict(request.query)
        data.update(query)

        return http_delete_request(trigger_id, **data)

    @staticmethod
    def html_request(trigger_id):
        """html request endpoint."""
        response.content_type = 'text/html'
        data = request.json if request.json is not None else {}

        # Also add parameters passed via the query string to the data, if any parameters have the same name then the query string has priority
        query = dict(request.query)
        data.update(query)

        return http_get_request(trigger_id, **data)

    @staticmethod
    @enable_cors
    def qr():
        """qr endpoint."""
        response.content_type = 'image/png'
        data = request.json if request.json is not None else {}

        # Also add parameters passed via the query string to the data, if any parameters have the same name then the query string has priority
        query = dict(request.query)
        data.update(query)

        return generate_qr(**data)

    @staticmethod
    @output_json
    @use_explorer
    @authentication_required
    def check_trigger(trigger_id):
        """check trigger endpoint."""
        response.content_type = 'application/json'
        return check_triggers(trigger_id)

    @staticmethod
    @output_json
    @use_explorer
    @authentication_required
    def check_all_triggers():
        """check all triggers endpoint."""
        response.content_type = 'application/json'
        return check_triggers()

    @staticmethod
    @output_json
    def get_actions():
        """Return all configured actions as JSON."""
        response.content_type = 'application/json'
        actions = get_actions()
        if actions is not None:
            return actions
        else:
            return {'error': 'Unable to retrieve action_ids'}

    @staticmethod
    @output_json
    @authentication_required
    def get_action(action_id):
        """Return the configuration for a specific action."""
        response.content_type = 'application/json'
        action_config = get_action_config(action_id)
        if action_config is not None:
            action_config = redact_action_config(action_config)
            return action_config
        else:
            return {'error': f'No action with id {action_id} found'}

    @staticmethod
    @output_json
    @authentication_required
    def save_action(action_id):
        """Save or update an action configuration."""
        response.content_type = 'application/json'
        return save_action(action_id, **request.json)

    @staticmethod
    @output_json
    @authentication_required
    def delete_action(action_id):
        """Delete an action by ID."""
        response.content_type = 'application/json'
        return delete_action(action_id)

    @staticmethod
    @output_json
    @authentication_required
    def run_action(action_id):
        """Run an action by ID."""
        response.content_type = 'application/json'
        return run_action(action_id)

    @staticmethod
    @output_json
    @authentication_required
    def get_reveal(action_id):
        """Return the reveal secret for a RevealSecretAction."""
        response.content_type = 'application/json'
        response.headers['Cache-Control'] = 'no-store'
        return get_reveal(action_id)

    @staticmethod
    @output_json
    @authentication_required
    def get_logs(filter_string):
        """Return the application logs."""
        response.content_type = 'application/json'
        return get_logs(filter_string=filter_string)

    @staticmethod
    @enable_cors
    def file_download(trigger_id):
        """file download endpoint."""
        response.content_type = 'image/png'
        data = request.json if request.json is not None else {}

        # Also add parameters passed via the query string to the data, if any parameters have the same name then the query string has priority
        query = dict(request.query)
        data.update(query)

        return file_download(trigger_id, **data)

    @staticmethod
    @enable_cors
    def upload_file():
        """upload file endpoint."""
        if get_enable_uploads() is False:
            LOG.error("File uploads are not enabled")
            response.status = 403
            return {"error": "File uploads are not enabled"}

        uploads_dir = get_uploads_dir()
        if not os.path.exists(uploads_dir):
            os.makedirs(uploads_dir)

        max_file_size = get_max_file_size()

        # Pre-check the advertised Content-Length BEFORE touching request.files.
        # Accessing request.files triggers Bottle's POST/_body machinery, which
        # buffers the entire request body into memory; checking here lets us
        # reject an oversized body before that buffering happens when the client
        # declares its size up front. This is defense-in-depth only: Content-Length
        # may be absent or inaccurate, so the bounded read below remains the
        # authoritative size guard.
        content_length = request.content_length
        if isinstance(content_length, int) and content_length > max_file_size:
            LOG.error(f"Declared content length {content_length} exceeds maximum allowed size of {max_file_size} bytes")
            response.status = 413
            return {"error": f"File size exceeds maximum allowed size of {max_file_size} bytes"}

        uploaded_file = request.files.get('file')

        if not uploaded_file:
            LOG.error("No file uploaded")
            response.status = 400
            return {"error": "No file uploaded"}

        allowed_extensions = get_allowed_extensions().split(',')
        file_extension = os.path.splitext(uploaded_file.filename)[1]

        if file_extension[1:] not in allowed_extensions:
            LOG.error(f"File extension {file_extension} is not allowed")
            response.status = 403
            return {"error": f"File extension {file_extension} is not allowed"}

        # Bounded read so we never buffer more than max_file_size (+1 to detect overflow)
        file_content = uploaded_file.file.read(max_file_size + 1)
        if len(file_content) > max_file_size:
            LOG.error(f"File size exceeds maximum allowed size of {max_file_size} bytes, file size is {len(file_content)} bytes")
            response.status = 413
            return {"error": f"File size exceeds maximum allowed size of {max_file_size} bytes, file size is {len(file_content)} bytes"}

        # Validate file type with python-magic
        mime = magic.Magic(mime=True)
        file_type = mime.from_buffer(file_content)
        LOG.info(f'Uploaded file type: {file_type}')
        if file_type.split('/')[1] not in allowed_extensions:
            LOG.error(f"File type {file_type} is not allowed")
            response.status = 403
            return {"error": f"File type {file_type} is not allowed"}

        # Reset the file pointer to the beginning
        uploaded_file.file.seek(0)

        unique_id = str(uuid.uuid4())
        file_path = os.path.join(uploads_dir, f"{unique_id}{file_extension}")

        try:
            uploaded_file.save(file_path)
            return {"file_id": f"{unique_id}{file_extension}", "file_name": uploaded_file.filename}

        except (ValueError, KeyError, TypeError, OSError) as e:
            response.status = 500
            return {"error": str(e)}

    @staticmethod
    @enable_cors
    def transcribe():
        """transcribe endpoint."""
        start = time.time()
        if get_enable_transcribe() is False:
            return HTTPResponse(status=403, body={"error": "Transcribe endpoint is not enabled"})

        max_file_size = get_max_file_size_transcribe()

        # Pre-check the advertised Content-Length BEFORE touching request.files.
        # Accessing request.files triggers Bottle's POST/_body machinery, which
        # buffers the entire request body into memory; checking here lets us
        # reject an oversized body before that buffering happens when the client
        # declares its size up front. This is defense-in-depth only: Content-Length
        # may be absent or inaccurate, so the bounded read below remains the
        # authoritative size guard.
        content_length = request.content_length
        if isinstance(content_length, int) and content_length > max_file_size:
            LOG.error(f"Declared content length {content_length} exceeds maximum allowed size of {max_file_size} bytes")
            return HTTPResponse(status=413, body={"error": f"File size exceeds maximum allowed size of {max_file_size} bytes"})

        uploaded_file = request.files.get('file')

        if not uploaded_file:
            return HTTPResponse(status=400, body={"error": "No file uploaded"})

        allowed_extensions = get_allowed_extensions_transcribe().split(',')
        file_extension = os.path.splitext(uploaded_file.filename)[1]

        if file_extension[1:] not in allowed_extensions:
            return HTTPResponse(status=403, body={"error": f"File extension {file_extension} is not allowed"})

        # Bounded read so we never buffer more than max_file_size (+1 to detect overflow)
        file_content = uploaded_file.file.read(max_file_size + 1)
        if len(file_content) > max_file_size:
            return HTTPResponse(status=413, body={"error": f"File size exceeds maximum allowed size of {max_file_size} bytes, file size is {len(file_content)} bytes"})

        # Validate file type with python-magic
        mime = magic.Magic(mime=True)
        file_type = mime.from_buffer(file_content)
        LOG.info(f'Transcribing audio, detected file type: {file_type}')
        if file_type not in ['audio/mpeg', 'video/webm', 'video/mp4', 'audio/ogg']:
            return HTTPResponse(status=403, body={"error": f"File type {file_type} is not allowed"})

        if file_type == 'video/mp4':
            # Audio file comes from FlutterFlow, which uses a different codec that is
            # incompatible; convert it to opus. Use a per-request temporary directory
            # (outside the shared CWD) so concurrent requests cannot clobber each
            # other's files and the temp files are always cleaned up.
            uploaded_file.file.seek(0)
            mp4_content = uploaded_file.file.read()
            uploaded_file.filename = 'opus_audio.opus'
            uploaded_file.file = _transcode_mp4_to_opus(mp4_content)


        # Reset the file pointer to the beginning
        uploaded_file.file.seek(0)

        LOG.info("Transcribing audio file")
        segments, _info = WHISPER_MODEL.transcribe(uploaded_file.file, beam_size=5, language="en", max_new_tokens=128, condition_on_previous_text=False)
        uploaded_file.file.close()

        transcription = {'segments': []}
        full_text = ""
        for segment in segments:
            transcription['segments'].append({"start": segment.start, "end": segment.end, "text": segment.text})
            full_text += segment.text + " "

        transcription['full_text'] = full_text.rstrip().lstrip()
        LOG.info(transcription['full_text'])

        end = time.time()
        transcription['calculation_time'] = end - start
        return transcription

def _transcode_mp4_to_opus(mp4_content):
    """Transcode AAC/MP4 audio bytes to Opus using per-request temp files.

    Each call uses its own private temporary directory so concurrent
    transcription requests cannot race on shared filenames. The directory
    (and its files) are removed automatically when the context exits, even
    if the conversion raises.
    """
    with tempfile.TemporaryDirectory() as tmpdir:
        mp4_path = os.path.join(tmpdir, 'audio.mp4')
        opus_path = os.path.join(tmpdir, 'audio.opus')
        with open(mp4_path, 'wb') as mp4_fp:
            mp4_fp.write(mp4_content)
        convert_aac_to_opus(mp4_path, opus_path)
        with open(opus_path, 'rb') as opus_fp:
            data = opus_fp.read()
    return io.BytesIO(data)


def convert_aac_to_opus(input_file, opus_file):
    """Convert an AAC audio file to Opus format using ffmpeg."""
    argv = ['ffmpeg', '-i', input_file, '-c:a', 'libopus', opus_file]
    result = subprocess.run(argv, shell=False, capture_output=True, check=False)
    if result.returncode != 0:
        raise ValueError(f'ffmpeg conversion failed: {result.stderr.decode(errors="replace")}')
    # Ensure the file is closed after it's used
    with open(opus_file, 'rb'):
        pass


def main():
    """Entry point: ensure host IP is configured, parse CLI args, and start the Bottle server."""
    # Check if the IP address in the configuration file is set, if not then set it
    configuration_file = os.path.join(PROGRAM_DIR, 'configuration', 'spellbook.conf')
    config = ConfigParser()
    config.read(os.path.join(PROGRAM_DIR, 'configuration', 'spellbook.conf'))
    if config.get(section='RESTAPI', option='host') == '':
        my_ip = what_is_my_ip()
        config.set(section='RESTAPI', option='host', value=my_ip)
        with open(configuration_file, 'w') as output_file:
            config.write(output_file)
            LOG.info(f'spellbook.conf file updated with host IP address: {my_ip}')

    # Create main parser
    parser = argparse.ArgumentParser(description='Bitcoin spellbookServer command line interface', formatter_class=argparse.RawDescriptionHelpFormatter)
    # parser.add_argument('-s', '--ssl', help='Run spellbook server with SSL', action='store_true')

    # Parse the command line arguments
    parser.parse_args()

    SpellbookRESTAPI()


if __name__ == "__main__":  # pragma: no cover
    main()
