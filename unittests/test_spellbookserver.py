#!/usr/bin/env python
"""
Tests for spellbookserver.py — the Valyrian Spellbook REST API server (Bottle).

The SpellbookRESTAPI.__init__ starts a web server via self.run(), so we mock
that out and test the endpoint callbacks as static methods.
"""
import importlib.util
import io
import logging
import os
import re
import sys
from typing import ClassVar
from unittest.mock import MagicMock, mock_open, patch

import pytest
from bottle import HTTPResponse, WSGIHeaderDict, response

# --- Module loading -----------------------------------------------------------
# spellbookserver.py imports heavy dependencies at module level (faster_whisper,
# hot wallet, etc.).  We patch the problematic ones before importing.

# Prevent WhisperModel from loading at import time
_transcribe_patcher = patch('spellbookserver.get_enable_transcribe', return_value=False)
_transcribe_patcher.start()

# Prevent server startup side-effects during import
_wallet_patcher = patch('spellbookserver.get_enable_wallet', return_value=False)
_wallet_patcher.start()

import spellbookserver as srv
from authentication import AuthenticationStatus
from spellbookserver import (
    REDACTED_VALUE,
    SpellbookRESTAPI,
    _is_redacted_header,
    _redact,
    _redact_explorers,
    _request_data,
    _require_json_field,
    _require_xpub_field,
    _transcode_mp4_to_opus,
    convert_aac_to_opus,
    enable_cors,
)

# Re-enable for individual tests if needed
_transcribe_patcher.stop()
_wallet_patcher.stop()


@pytest.fixture(autouse=True)
def _passthrough_output_json():
    """Make @output_json decorator return raw objects instead of JSON strings."""
    with patch('decorators.simplejson.dumps', side_effect=lambda x, **kw: x):
        yield


# --- Fixtures -----------------------------------------------------------------
@pytest.fixture
def mock_bottle_request():
    """Patch bottle.request for endpoint tests."""
    with patch('spellbookserver.request') as mock_req:
        mock_req.json = None
        mock_req.query = MagicMock()
        mock_req.query.explorer = ''
        mock_req.query.confirmations = '6'
        mock_req.method = 'GET'
        mock_req.remote_addr = '127.0.0.1'
        mock_req.url = 'http://localhost/test'
        mock_req.headers = {}
        mock_req.files = MagicMock()
        yield mock_req


@pytest.fixture
def mock_bottle_response():
    """Patch bottle.response for endpoint tests."""
    with patch('spellbookserver.response') as mock_resp:
        mock_resp.content_type = 'text/html'
        mock_resp.status = 200
        mock_resp.headers = MagicMock()
        yield mock_resp


# --- enable_cors tests --------------------------------------------------------
class TestEnableCors:
    def test_allowed_origin_echoed_back(self):
        """Allowed origin is echoed back, Vary set, no credentials, fn called."""
        fn = MagicMock(return_value='result')

        with patch('spellbookserver.response') as mock_resp, \
             patch('spellbookserver.request') as mock_req, \
             patch('spellbookserver.get_cors_allowed_origins', return_value=['https://app.example.com']):
            mock_resp.headers = {}
            mock_req.headers = {'Origin': 'https://app.example.com'}

            result = enable_cors(fn)()
            assert result == 'result'
            fn.assert_called_once_with()
            assert mock_resp.headers['Access-Control-Allow-Origin'] == 'https://app.example.com'
            assert 'Access-Control-Allow-Credentials' not in mock_resp.headers
            assert mock_resp.headers['Vary'] == 'Origin'

    def test_disallowed_origin_no_cors_headers(self):
        """Disallowed origin sets no ACAO/ACAC, but methods/headers still set."""
        fn = MagicMock(return_value='result')

        with patch('spellbookserver.response') as mock_resp, \
             patch('spellbookserver.request') as mock_req, \
             patch('spellbookserver.get_cors_allowed_origins', return_value=['https://app.example.com']):
            mock_resp.headers = {}
            mock_req.headers = {'Origin': 'https://evil.example.com'}

            result = enable_cors(fn)()
            assert result == 'result'
            fn.assert_called_once_with()
            assert 'Access-Control-Allow-Origin' not in mock_resp.headers
            assert 'Access-Control-Allow-Credentials' not in mock_resp.headers
            assert 'GET' in mock_resp.headers['Access-Control-Allow-Methods']
            assert 'Authorization' in mock_resp.headers['Access-Control-Allow-Headers']

    def test_missing_origin_no_cors_headers(self):
        """Missing Origin header results in no ACAO/ACAC."""
        fn = MagicMock(return_value='result')

        with patch('spellbookserver.response') as mock_resp, \
             patch('spellbookserver.request') as mock_req, \
             patch('spellbookserver.get_cors_allowed_origins', return_value=['https://app.example.com']):
            mock_resp.headers = {}
            mock_req.headers = {'X-Other': 'val'}

            result = enable_cors(fn)()
            assert result == 'result'
            fn.assert_called_once_with()
            assert 'Access-Control-Allow-Origin' not in mock_resp.headers
            assert 'Access-Control-Allow-Credentials' not in mock_resp.headers

    def test_request_headers_none(self):
        """request.headers being None is treated as no origin."""
        fn = MagicMock(return_value='result')

        with patch('spellbookserver.response') as mock_resp, \
             patch('spellbookserver.request') as mock_req, \
             patch('spellbookserver.get_cors_allowed_origins', return_value=['https://app.example.com']):
            mock_resp.headers = {}
            mock_req.headers = None

            result = enable_cors(fn)()
            assert result == 'result'
            fn.assert_called_once_with()
            assert 'Access-Control-Allow-Origin' not in mock_resp.headers
            assert 'Access-Control-Allow-Credentials' not in mock_resp.headers

    def test_empty_allow_list(self):
        """Empty allow-list results in no ACAO/ACAC."""
        fn = MagicMock(return_value='result')

        with patch('spellbookserver.response') as mock_resp, \
             patch('spellbookserver.request') as mock_req, \
             patch('spellbookserver.get_cors_allowed_origins', return_value=[]):
            mock_resp.headers = {}
            mock_req.headers = {'Origin': 'https://app.example.com'}

            result = enable_cors(fn)()
            assert result == 'result'
            fn.assert_called_once_with()
            assert 'Access-Control-Allow-Origin' not in mock_resp.headers
            assert 'Access-Control-Allow-Credentials' not in mock_resp.headers

    def test_methods_and_headers_values(self):
        """Methods header drops 'authorization' token; headers include Authorization."""
        with patch('spellbookserver.response') as mock_resp, \
             patch('spellbookserver.request') as mock_req, \
             patch('spellbookserver.get_cors_allowed_origins', return_value=['https://app.example.com']):
            mock_resp.headers = {}
            mock_req.headers = {'Origin': 'https://app.example.com'}

            enable_cors(lambda: None)()

            methods = mock_resp.headers['Access-Control-Allow-Methods']
            assert 'authorization' not in methods
            assert 'DELETE' in methods
            assert 'GET' in methods
            allow_headers = mock_resp.headers['Access-Control-Allow-Headers']
            assert 'Authorization' in allow_headers

    def test_preserves_name(self):
        """enable_cors preserves the wrapped function's __name__."""
        def my_named_fn():
            return 'result'

        assert enable_cors(my_named_fn).__name__ == 'my_named_fn'

    def test_httpresponse_gets_cors_headers(self):
        """CORS headers are also propagated onto a returned HTTPResponse."""
        fn = MagicMock(return_value=HTTPResponse(status=204))

        with patch('spellbookserver.response') as mock_resp, \
             patch('spellbookserver.request') as mock_req, \
             patch('spellbookserver.get_cors_allowed_origins', return_value=['https://app.example.com']):
            mock_resp.headers = {}
            mock_req.headers = {'Origin': 'https://app.example.com'}

            result = enable_cors(fn)()

            assert result.status_code == 204
            assert result.headers['Access-Control-Allow-Origin'] == 'https://app.example.com'
            assert result.headers['Vary'] == 'Origin'
            assert 'Access-Control-Allow-Credentials' not in result.headers
            assert 'OPTIONS' in result.headers['Access-Control-Allow-Methods']
            assert 'Authorization' in result.headers['Access-Control-Allow-Headers']

    def test_httpresponse_no_origin_gets_no_acao(self):
        """A returned HTTPResponse without an allowed origin gets no ACAO header."""
        fn = MagicMock(return_value=HTTPResponse(status=403, body={'error': 'x'}))

        with patch('spellbookserver.response') as mock_resp, \
             patch('spellbookserver.request') as mock_req, \
             patch('spellbookserver.get_cors_allowed_origins', return_value=[]):
            mock_resp.headers = {}
            mock_req.headers = {'Origin': 'https://evil.example.com'}

            result = enable_cors(fn)()

            assert result.status_code == 403
            assert 'Access-Control-Allow-Origin' not in result.headers
            assert 'Access-Control-Allow-Credentials' not in result.headers


class TestCorsPreflight:
    def test_cors_preflight_response_returns_204(self):
        """The module helper returns an empty HTTPResponse with status 204."""
        from spellbookserver import cors_preflight_response

        result = cors_preflight_response()
        assert isinstance(result, HTTPResponse)
        assert result.status_code == 204
        assert result.body == ''

    def test_cors_preflight_returns_204_with_headers(self):
        """cors_preflight returns 204 and sets CORS headers (no credentials)."""
        with patch('spellbookserver.response') as mock_resp, \
             patch('spellbookserver.request') as mock_req, \
             patch('spellbookserver.get_cors_allowed_origins', return_value=['https://app.example.com']):
            mock_resp.headers = {}
            mock_req.headers = {'Origin': 'https://app.example.com'}

            result = SpellbookRESTAPI.cors_preflight()

            assert isinstance(result, HTTPResponse)
            assert result.status_code == 204
            assert result.body == ''
            assert mock_resp.headers['Access-Control-Allow-Origin'] == 'https://app.example.com'
            assert result.headers['Access-Control-Allow-Origin'] == 'https://app.example.com'
            assert 'Access-Control-Allow-Credentials' not in mock_resp.headers
            assert 'Access-Control-Allow-Credentials' not in result.headers

    def test_cors_preflight_disallowed_origin_no_acao(self):
        """cors_preflight with a disallowed origin still returns 204 without ACAO."""
        with patch('spellbookserver.response') as mock_resp, \
             patch('spellbookserver.request') as mock_req, \
             patch('spellbookserver.get_cors_allowed_origins', return_value=[]):
            mock_resp.headers = {}
            mock_req.headers = {'Origin': 'https://evil.example.com'}

            result = SpellbookRESTAPI.cors_preflight()

            assert result.status_code == 204
            assert 'Access-Control-Allow-Origin' not in mock_resp.headers
            assert 'Access-Control-Allow-Origin' not in result.headers


# --- log_to_logger tests ------------------------------------------------------
class TestLogToLogger:
    def test_log_to_logger_success(self):
        """Test log_to_logger wrapper logs request and response."""
        with patch('spellbookserver.request') as mock_req, \
             patch('spellbookserver.response') as mock_resp, \
             patch('spellbookserver.REQUESTS_LOG') as mock_req_log, \
             patch('spellbookserver.LOG'):
            mock_req.remote_addr = '127.0.0.1'
            mock_req.method = 'GET'
            mock_req.url = 'http://localhost/ping'
            mock_req.headers = {'X-Test': 'val'}
            mock_req.json = None
            mock_resp.status = '200 OK'

            api = MagicMock(spec=SpellbookRESTAPI)
            # Bypass __init__ which starts the server
            wrapper = SpellbookRESTAPI.log_to_logger(api, lambda: {'ok': True})
            result = wrapper()
            assert result == {'ok': True}
            assert mock_req_log.info.call_count >= 3

    def test_log_to_logger_with_json_body(self):
        """Test log_to_logger logs JSON body when present."""
        with patch('spellbookserver.request') as mock_req, \
             patch('spellbookserver.response') as mock_resp, \
             patch('spellbookserver.REQUESTS_LOG') as mock_req_log, \
             patch('spellbookserver.LOG'):
            mock_req.remote_addr = '127.0.0.1'
            mock_req.method = 'POST'
            mock_req.url = 'http://localhost/save'
            mock_req.headers = {}
            mock_req.json = {'key': 'value'}
            mock_resp.status = '200 OK'

            api = MagicMock(spec=SpellbookRESTAPI)
            wrapper = SpellbookRESTAPI.log_to_logger(api, lambda: 'done')
            wrapper()
            # Should have logged the body key
            body_calls = [str(c) for c in mock_req_log.info.call_args_list]
            assert any('BODY' in b for b in body_calls)

    def test_log_to_logger_non_dict_json_body(self):
        """Test log_to_logger does not log body lines for non-dict JSON body."""
        with patch('spellbookserver.request') as mock_req, \
             patch('spellbookserver.response') as mock_resp, \
             patch('spellbookserver.REQUESTS_LOG') as mock_req_log, \
             patch('spellbookserver.LOG'):
            mock_req.remote_addr = '127.0.0.1'
            mock_req.method = 'POST'
            mock_req.url = 'http://localhost/save'
            mock_req.headers = {}
            mock_req.json = []
            mock_resp.status = '200 OK'

            api = MagicMock(spec=SpellbookRESTAPI)
            wrapper = SpellbookRESTAPI.log_to_logger(api, lambda: 'done')
            result = wrapper()
            assert result == 'done'
            assert not any('BODY' in str(c) for c in mock_req_log.info.call_args_list)

    def test_log_to_logger_exception(self):
        """Test log_to_logger handles exceptions and logs them."""
        with patch('spellbookserver.request') as mock_req, \
             patch('spellbookserver.response') as mock_resp, \
             patch('spellbookserver.REQUESTS_LOG'), \
             patch('spellbookserver.LOG') as mock_log, \
             patch('spellbookserver.get_mail_on_exception', return_value=False):
            mock_req.remote_addr = '127.0.0.1'
            mock_req.method = 'GET'
            mock_req.url = 'http://localhost/bad'
            mock_req.headers = {}
            mock_req.json = None
            mock_resp.status = '200 OK'

            def boom():
                raise ValueError('test error')

            api = MagicMock(spec=SpellbookRESTAPI)
            wrapper = SpellbookRESTAPI.log_to_logger(api, boom)
            result = wrapper()
            # The exception path now sets an error status and returns a
            # parseable JSON error body instead of the raw response object.
            assert mock_resp.status == 500
            assert result == {'error': 'Internal server error'}
            mock_log.error.assert_called()

    def test_log_to_logger_exception_with_mail(self):
        """Test log_to_logger sends mail on exception when enabled."""
        with patch('spellbookserver.request') as mock_req, \
             patch('spellbookserver.response') as mock_resp, \
             patch('spellbookserver.REQUESTS_LOG'), \
             patch('spellbookserver.LOG'), \
             patch('spellbookserver.get_mail_on_exception', return_value=True), \
             patch('spellbookserver.get_notification_email', return_value='a@b.c'), \
             patch('spellbookserver.get_host', return_value='localhost'), \
             patch('spellbookserver.sendmail') as mock_send:
            mock_req.remote_addr = '127.0.0.1'
            mock_req.method = 'GET'
            mock_req.url = 'http://localhost/bad'
            mock_req.headers = {}
            mock_req.json = None
            mock_resp.status = '200 OK'

            api = MagicMock(spec=SpellbookRESTAPI)
            wrapper = SpellbookRESTAPI.log_to_logger(api, lambda: (_ for _ in ()).throw(ValueError('boom')))
            result = wrapper()
            mock_send.assert_called_once()
            assert mock_resp.status == 500
            assert result == {'error': 'Internal server error'}

    def test_log_to_logger_redacts_sensitive_headers(self):
        """Test log_to_logger redacts sensitive header values."""
        with patch('spellbookserver.request') as mock_req, \
             patch('spellbookserver.response') as mock_resp, \
             patch('spellbookserver.REQUESTS_LOG') as mock_req_log, \
             patch('spellbookserver.LOG'):
            mock_req.remote_addr = '127.0.0.1'
            mock_req.method = 'GET'
            mock_req.url = 'http://localhost/ping'
            mock_req.headers = WSGIHeaderDict({
                'HTTP_API_KEY': 'super-secret',
                'HTTP_API_SIGN': 'sig',
                'HTTP_API_NONCE': '123',
                'HTTP_AUTHORIZATION': 'Bearer x',
                'HTTP_COOKIE': 'session=abc',
                'HTTP_X_TEST': 'safe',
            })
            mock_req.json = None
            mock_resp.status = '200 OK'

            api = MagicMock(spec=SpellbookRESTAPI)
            wrapper = SpellbookRESTAPI.log_to_logger(api, lambda: 'done')
            wrapper()

            logged = [str(c) for c in mock_req_log.info.call_args_list]

            api_key_calls = [s for s in logged if 'Api-Key' in s]
            assert api_key_calls
            assert any(REDACTED_VALUE in s for s in api_key_calls)
            assert all('super-secret' not in s for s in api_key_calls)

            assert any('X-Test' in s and 'safe' in s for s in logged)

            all_logged = ''.join(logged)
            for secret in ('super-secret', 'sig', '123', 'Bearer x', 'session=abc'):
                assert secret not in all_logged

    def test_log_to_logger_redacts_real_wsgi_header_dict(self):
        """Guard the production path with a real Bottle WSGIHeaderDict.

        WSGIHeaderDict turns 'HTTP_API_KEY' into 'Api-Key', which is the exact
        spelling that previously leaked in cleartext.
        """
        with patch('spellbookserver.request') as mock_req, \
             patch('spellbookserver.response') as mock_resp, \
             patch('spellbookserver.REQUESTS_LOG') as mock_req_log, \
             patch('spellbookserver.LOG'):
            mock_req.remote_addr = '127.0.0.1'
            mock_req.method = 'POST'
            mock_req.url = 'http://localhost/api/trigger1'
            mock_req.headers = WSGIHeaderDict({
                'HTTP_API_KEY': 'super-secret',
                'HTTP_API_SIGN': 'supersig',
                'HTTP_API_NONCE': 'supernonce',
                'HTTP_AUTHORIZATION': 'Bearer supersecret',
                'HTTP_COOKIE': 'session=supersecret',
                'HTTP_X_TEST': 'safe',
            })
            mock_req.json = None
            mock_resp.status = '200 OK'

            api = MagicMock(spec=SpellbookRESTAPI)
            wrapper = SpellbookRESTAPI.log_to_logger(api, lambda: 'done')
            wrapper()

            logged = [str(c) for c in mock_req_log.info.call_args_list]
            all_logged = ''.join(logged)

            for secret in ('super-secret', 'supersig', 'supernonce', 'Bearer supersecret', 'session=supersecret'):
                assert secret not in all_logged

            assert all(REDACTED_VALUE in s for s in logged if 'Api-Key' in s)
            assert all(REDACTED_VALUE in s for s in logged if 'Api-Sign' in s)
            assert all(REDACTED_VALUE in s for s in logged if 'Api-Nonce' in s)
            assert any('X-Test' in s and 'safe' in s for s in logged)

    def test_is_redacted_header(self):
        """Test _is_redacted_header normalizes case and underscores."""
        for name in ('Api-Key', 'api-key', 'API_Key', 'api_key', 'Api-Sign',
                     'API_Sign', 'Api-Nonce', 'API_Nonce', 'Authorization',
                     'authorization', 'Cookie', 'cookie'):
            assert _is_redacted_header(name) is True
        for name in ('X-Test', 'Content-Type', 'User-Agent', 'Accept'):
            assert _is_redacted_header(name) is False

    def test_log_to_logger_redacts_sensitive_body_keys(self):
        """Test log_to_logger redacts sensitive JSON body values."""
        with patch('spellbookserver.request') as mock_req, \
             patch('spellbookserver.response') as mock_resp, \
             patch('spellbookserver.REQUESTS_LOG') as mock_req_log, \
             patch('spellbookserver.LOG'):
            mock_req.remote_addr = '127.0.0.1'
            mock_req.method = 'POST'
            mock_req.url = 'http://localhost/save'
            mock_req.headers = {}
            mock_req.json = {
                'api_key': 'secret-api-key',
                'private_key': 'xprv123',
                'mnemonic': 'word word',
                'password': 'hunter2',
                'nonce': 'keepme',
            }
            mock_resp.status = '200 OK'

            api = MagicMock(spec=SpellbookRESTAPI)
            wrapper = SpellbookRESTAPI.log_to_logger(api, lambda: 'done')
            wrapper()

            logged = [str(c) for c in mock_req_log.info.call_args_list]
            all_logged = ''.join(logged)

            for secret in ('secret-api-key', 'xprv123', 'word word', 'hunter2'):
                assert secret not in all_logged

            assert any('nonce' in s and 'keepme' in s for s in logged)

    def test_redact_helper(self):
        """Test the _redact helper redacts sensitive keys directly."""
        result = _redact({
            'API_Key': 'sekret-api-key',
            'api_secret': 'sekret-api-secret',
            'secret': 'sekret-secret',
            'private_key': 'sekret-private-key',
            'privkey': 'sekret-privkey',
            'mnemonic': 'sekret-mnemonic',
            'xpriv': 'sekret-xpriv',
            'password': 'sekret-password',
            'passphrase': 'sekret-passphrase',
            'seed': 'sekret-seed',
            'API_Sign': 'sekret-api-sign',
            'safe': 'visible',
        })

        secrets = (
            'sekret-api-key',
            'sekret-secret',
            'sekret-private-key',
            'sekret-privkey',
            'sekret-mnemonic',
            'sekret-xpriv',
            'sekret-password',
            'sekret-passphrase',
            'sekret-seed',
            'sekret-api-sign',
            'sekret-api-secret',
        )

        for key in ('API_Key', 'api_secret', 'secret', 'private_key', 'privkey',
                    'mnemonic', 'xpriv', 'password', 'passphrase', 'seed', 'API_Sign'):
            assert result[key] == REDACTED_VALUE

        assert result['safe'] == 'visible'

        serialized = str(result)
        for secret in secrets:
            assert secret not in serialized

        assert _redact({'Api_Key': 'mixed'})['Api_Key'] == REDACTED_VALUE
        assert 'sekret-mixed-case' not in str(_redact({'Api_Key': 'sekret-mixed-case'}))
        assert _redact({'Api_Key': 'sekret-mixed-case'})['Api_Key'] == REDACTED_VALUE


# --- Static endpoint tests ----------------------------------------------------
class TestPing:
    @patch('spellbookserver.LOG')
    @patch('spellbookserver.response')
    def test_ping(self, mock_resp, mock_log):
        result = SpellbookRESTAPI.ping()
        assert result == {'success': True}
        assert mock_resp.content_type == 'application/json'


class TestGetLlms:
    @patch('spellbookserver.response')
    @patch('spellbookserver.load_llms')
    def test_get_llms_with_data(self, mock_load, mock_resp):
        mock_load.return_value = {'OpenAI:gpt-4o': {}, 'Anthropic:claude': {}}
        result = SpellbookRESTAPI.get_llms()
        assert 'OpenAI:gpt-4o' in result
        assert 'Anthropic:claude' in result

    @patch('spellbookserver.response')
    @patch('spellbookserver.load_llms')
    def test_get_llms_none(self, mock_load, mock_resp):
        mock_load.return_value = None
        result = SpellbookRESTAPI.get_llms()
        assert 'error' in result


class TestGetLlmConfig:
    @patch('spellbookserver.response')
    @patch('spellbookserver.get_llm_config')
    def test_get_llm_config_with_api_key(self, mock_get, mock_resp):
        mock_get.return_value = {'name': 'test', 'api_key': 'secret123'}
        result = SpellbookRESTAPI.get_llm_config('test-llm')
        assert result['api_key'] == '********'

    @patch('spellbookserver.response')
    @patch('spellbookserver.get_llm_config')
    def test_get_llm_config_without_api_key(self, mock_get, mock_resp):
        mock_get.return_value = {'name': 'test'}
        result = SpellbookRESTAPI.get_llm_config('test-llm')
        assert result['name'] == 'test'

    @patch('spellbookserver.response')
    @patch('spellbookserver.get_llm_config')
    def test_get_llm_config_empty_api_key(self, mock_get, mock_resp):
        mock_get.return_value = {'name': 'test', 'api_key': ''}
        result = SpellbookRESTAPI.get_llm_config('test-llm')
        assert result['api_key'] == ''

    @patch('spellbookserver.response')
    @patch('spellbookserver.get_llm_config')
    def test_get_llm_config_none_api_key(self, mock_get, mock_resp):
        mock_get.return_value = {'name': 'test', 'api_key': None}
        result = SpellbookRESTAPI.get_llm_config('test-llm')
        assert result['api_key'] is None

    @patch('spellbookserver.response')
    @patch('spellbookserver.get_llm_config')
    def test_get_llm_config_not_found(self, mock_get, mock_resp):
        mock_get.return_value = None
        result = SpellbookRESTAPI.get_llm_config('nope')
        assert 'error' in result


class TestSaveLlmConfig:
    @patch('spellbookserver.save_llm_config')
    @patch('spellbookserver.request')
    def test_save_llm_config(self, mock_req, mock_save):
        with patch('decorators.check_authentication') as mock_dec:
            mock_dec.return_value = 'OK'
            mock_req.json = {'name': 'test'}
            SpellbookRESTAPI.save_llm_config('test-llm')
            mock_save.assert_called_once_with('test-llm', {'name': 'test'})

    @patch('spellbookserver.LOG')
    @patch('spellbookserver.response')
    @patch('spellbookserver.save_llm_config')
    @patch('spellbookserver.request')
    def test_save_llm_config_non_dict_json(self, mock_req, mock_save, mock_resp, mock_log):
        with patch('decorators.check_authentication') as mock_dec:
            mock_dec.return_value = 'OK'
            mock_req.json = ['a', 'list']
            result = SpellbookRESTAPI.save_llm_config('test-llm')
            assert mock_resp.status == 400
            assert 'error' in result
            mock_save.assert_not_called()

    @patch('spellbookserver.LOG')
    @patch('spellbookserver.response')
    @patch('spellbookserver.save_llm_config')
    def test_save_llm_config_malformed_json(self, mock_save, mock_resp, mock_log):
        class _MalformedJsonRequest:
            @property
            def json(self):
                raise ValueError('malformed JSON')

        with patch('decorators.check_authentication') as mock_dec, \
             patch('spellbookserver.request', new=_MalformedJsonRequest()):
            mock_dec.return_value = 'OK'
            result = SpellbookRESTAPI.save_llm_config('test-llm')
            assert mock_resp.status == 400
            assert result == {'error': 'Invalid LLM configuration: expected a JSON object'}
            mock_save.assert_not_called()


class TestDeleteLlm:
    @patch('spellbookserver.delete_llm')
    def test_delete_llm(self, mock_del):
        with patch('decorators.check_authentication') as mock_dec:
            mock_dec.return_value = 'OK'
            SpellbookRESTAPI.delete_llm('test-llm')
            mock_del.assert_called_once_with('test-llm')


class TestGetExplorers:
    @patch('spellbookserver.response')
    @patch('spellbookserver.get_explorers')
    def test_get_explorers_with_data(self, mock_get, mock_resp):
        mock_get.return_value = ['blockstream', 'blockchain.info']
        with patch('decorators.check_authentication') as mock_dec:
            mock_dec.return_value = 'OK'
            result = SpellbookRESTAPI.get_explorers()
            assert result == ['blockstream', 'blockchain.info']

    @patch('spellbookserver.response')
    @patch('spellbookserver.get_explorers')
    def test_get_explorers_with_dict_of_configs(self, mock_get, mock_resp):
        mock_get.return_value = {'name': 'blockstream', 'api_key': 'super-secret'}
        with patch('decorators.check_authentication') as mock_dec:
            mock_dec.return_value = 'OK'
            result = SpellbookRESTAPI.get_explorers()
            assert result['api_key'] == REDACTED_VALUE

    @patch('spellbookserver.response')
    @patch('spellbookserver.get_explorers')
    def test_get_explorers_none(self, mock_get, mock_resp):
        mock_get.return_value = None
        with patch('decorators.check_authentication') as mock_dec:
            mock_dec.return_value = 'OK'
            result = SpellbookRESTAPI.get_explorers()
            assert 'error' in result

    @patch('spellbookserver.response')
    @patch('spellbookserver.get_explorers')
    def test_get_explorers_requires_authentication(self, mock_get, mock_resp):
        mock_get.return_value = ['blockstream', 'blockchain.info']
        with patch('decorators.check_authentication') as mock_dec:
            mock_dec.return_value = 'No API key supplied'
            result = SpellbookRESTAPI.get_explorers()
            assert 'error' in result
            assert 'blockstream' not in result


class TestGetExplorerConfig:
    @patch('spellbookserver.response')
    @patch('spellbookserver.get_explorer_config')
    def test_get_explorer_config_found(self, mock_get, mock_resp):
        mock_get.return_value = {'name': 'blockstream'}
        with patch('decorators.check_authentication') as mock_dec:
            mock_dec.return_value = 'OK'
            result = SpellbookRESTAPI.get_explorer_config('blockstream')
            assert result['name'] == 'blockstream'

    @patch('spellbookserver.response')
    @patch('spellbookserver.get_explorer_config')
    def test_get_explorer_config_redacts_api_key(self, mock_get, mock_resp):
        mock_get.return_value = {'name': 'blockstream', 'api_key': 'super-secret'}
        with patch('decorators.check_authentication') as mock_dec:
            mock_dec.return_value = 'OK'
            result = SpellbookRESTAPI.get_explorer_config('blockstream')
            assert result['api_key'] == REDACTED_VALUE
            assert result['name'] == 'blockstream'

    @patch('spellbookserver.response')
    @patch('spellbookserver.get_explorer_config')
    def test_get_explorer_config_not_found(self, mock_get, mock_resp):
        mock_get.return_value = None
        with patch('decorators.check_authentication') as mock_dec:
            mock_dec.return_value = 'OK'
            result = SpellbookRESTAPI.get_explorer_config('nope')
            assert 'error' in result


class TestRedactExplorers:
    def test_redact_explorers_dict(self):
        result = _redact_explorers({'api_key': 'explorer-api-key-sekret', 'name': 'blockstream'})
        assert result['api_key'] == REDACTED_VALUE
        assert result['name'] == 'blockstream'
        assert 'explorer-api-key-sekret' not in str(result)
        assert 'blockstream' in str(result)

    def test_redact_explorers_list_of_ids(self):
        result = _redact_explorers(['blockstream.info', 'btc.com'])
        assert result == ['blockstream.info', 'btc.com']

    def test_redact_explorers_list_with_dict(self):
        result = _redact_explorers(['blockstream.info', {'api_key': 'explorer-api-key-sekret'}, 'btc.com'])
        assert result[0] == 'blockstream.info'
        assert result[1]['api_key'] == REDACTED_VALUE
        assert result[2] == 'btc.com'
        assert 'explorer-api-key-sekret' not in str(result)
        assert 'blockstream.info' in str(result)
        assert 'btc.com' in str(result)

    def test_redact_explorers_non_dict_non_list(self):
        assert _redact_explorers(None) is None
        assert _redact_explorers('blockstream.info') == 'blockstream.info'


class TestSaveExplorer:
    @patch('spellbookserver.response')
    @patch('spellbookserver.save_explorer')
    @patch('spellbookserver.request')
    def test_save_explorer(self, mock_req, mock_save, mock_resp):
        mock_req.json = {'name': 'blockstream'}
        with patch('decorators.check_authentication') as mock_dec:
            mock_dec.return_value = 'OK'
            SpellbookRESTAPI.save_explorer('blockstream')
            mock_save.assert_called_once_with('blockstream', {'name': 'blockstream'})


class TestDeleteExplorer:
    @patch('spellbookserver.response')
    @patch('spellbookserver.delete_explorer')
    def test_delete_explorer(self, mock_delete, mock_resp):
        with patch('decorators.check_authentication') as mock_dec:
            mock_dec.return_value = 'OK'
            SpellbookRESTAPI.delete_explorer('blockstream')
            mock_delete.assert_called_once_with('blockstream')


class TestIndexAndFavicon:
    def test_index(self):
        instance = MagicMock(spec=SpellbookRESTAPI)
        result = SpellbookRESTAPI.index(instance)
        assert result is None

    @patch('spellbookserver.static_file')
    def test_get_favicon(self, mock_static):
        SpellbookRESTAPI.get_favicon()
        mock_static.assert_called_once_with('favicon.ico', root='.')


class TestBlockchainEndpoints:
    @patch('spellbookserver.response')
    @patch('spellbookserver.latest_block')
    @patch('decorators.get_last_explorer', return_value='blockstream')
    @patch('decorators.clear_explorer')
    @patch('decorators.set_explorer')
    @patch('spellbookserver.request')
    def test_get_latest_block(self, mock_req, mock_set, mock_clear, mock_last, mock_block, mock_resp):
        mock_req.query.explorer = ''
        mock_block.return_value = {'height': 800000}
        result = SpellbookRESTAPI.get_latest_block()
        assert result['height'] == 800000

    @patch('spellbookserver.response')
    @patch('spellbookserver.block_by_height')
    @patch('decorators.get_last_explorer', return_value='blockstream')
    @patch('decorators.clear_explorer')
    @patch('decorators.set_explorer')
    @patch('spellbookserver.request')
    def test_get_block_by_height(self, mock_req, mock_set, mock_clear, mock_last, mock_block, mock_resp):
        mock_req.query.explorer = ''
        mock_block.return_value = {'hash': 'abc'}
        result = SpellbookRESTAPI.get_block_by_height(800000)
        assert result['hash'] == 'abc'

    @patch('spellbookserver.response')
    @patch('spellbookserver.block_by_hash')
    @patch('decorators.get_last_explorer', return_value='blockstream')
    @patch('decorators.clear_explorer')
    @patch('decorators.set_explorer')
    @patch('spellbookserver.request')
    def test_get_block_by_hash(self, mock_req, mock_set, mock_clear, mock_last, mock_block, mock_resp):
        mock_req.query.explorer = ''
        mock_block.return_value = {'height': 800000}
        result = SpellbookRESTAPI.get_block_by_hash('abcdef')
        assert result['height'] == 800000

    @patch('spellbookserver.response')
    @patch('spellbookserver.prime_input_address')
    @patch('decorators.get_last_explorer', return_value='blockstream')
    @patch('decorators.clear_explorer')
    @patch('decorators.set_explorer')
    @patch('spellbookserver.request')
    def test_get_prime_input_address(self, mock_req, mock_set, mock_clear, mock_last, mock_prime, mock_resp):
        mock_req.query.explorer = ''
        mock_prime.return_value = {'address': '1abc'}
        result = SpellbookRESTAPI.get_prime_input_address('txid123')
        assert result['address'] == '1abc'

    @patch('spellbookserver.response')
    @patch('spellbookserver.transaction')
    @patch('decorators.get_last_explorer', return_value='blockstream')
    @patch('decorators.clear_explorer')
    @patch('decorators.set_explorer')
    @patch('spellbookserver.request')
    def test_get_transaction(self, mock_req, mock_set, mock_clear, mock_last, mock_tx, mock_resp):
        mock_req.query.explorer = ''
        mock_tx.return_value = {'txid': 'abc'}
        result = SpellbookRESTAPI.get_transaction('txid123')
        assert result['txid'] == 'abc'

    @patch('spellbookserver.response')
    @patch('spellbookserver.transactions')
    @patch('decorators.get_last_explorer', return_value='blockstream')
    @patch('decorators.clear_explorer')
    @patch('decorators.set_explorer')
    @patch('spellbookserver.request')
    def test_get_transactions(self, mock_req, mock_set, mock_clear, mock_last, mock_txs, mock_resp):
        mock_req.query.explorer = ''
        mock_txs.return_value = [{'txid': 'abc'}]
        result = SpellbookRESTAPI.get_transactions('1abc')
        assert result[0]['txid'] == 'abc'

    @patch('spellbookserver.response')
    @patch('spellbookserver.balance')
    @patch('decorators.get_last_explorer', return_value='blockstream')
    @patch('decorators.clear_explorer')
    @patch('decorators.set_explorer')
    @patch('spellbookserver.request')
    def test_get_balance(self, mock_req, mock_set, mock_clear, mock_last, mock_bal, mock_resp):
        mock_req.query.explorer = ''
        mock_bal.return_value = {'balance': 1000}
        result = SpellbookRESTAPI.get_balance('1abc')
        assert result['balance'] == 1000

    @patch('spellbookserver.response')
    @patch('spellbookserver.utxos')
    @patch('decorators.get_last_explorer', return_value='blockstream')
    @patch('decorators.clear_explorer')
    @patch('decorators.set_explorer')
    @patch('spellbookserver.request')
    def test_get_utxos(self, mock_req, mock_set, mock_clear, mock_last, mock_utxos, mock_resp):
        mock_req.query.explorer = ''
        mock_req.query.confirmations = '6'
        mock_utxos.return_value = [{'txid': 'abc'}]
        result = SpellbookRESTAPI.get_utxos('1abc')
        assert result[0]['txid'] == 'abc'


class TestInputEndpoints:
    @patch('spellbookserver.response')
    @patch('spellbookserver.get_sil')
    @patch('decorators.get_last_explorer', return_value='blockstream')
    @patch('decorators.clear_explorer')
    @patch('decorators.set_explorer')
    @patch('spellbookserver.request')
    def test_get_sil(self, mock_req, mock_set, mock_clear, mock_last, mock_sil, mock_resp):
        mock_req.query.explorer = ''
        mock_req.json = {'block_height': 800000}
        mock_sil.return_value = {'sil': []}
        SpellbookRESTAPI.get_sil('1abc')
        mock_sil.assert_called_once_with('1abc', 800000)

    @patch('spellbookserver.response')
    @patch('spellbookserver.get_profile')
    @patch('decorators.get_last_explorer', return_value='blockstream')
    @patch('decorators.clear_explorer')
    @patch('decorators.set_explorer')
    @patch('spellbookserver.request')
    def test_get_profile(self, mock_req, mock_set, mock_clear, mock_last, mock_prof, mock_resp):
        mock_req.query.explorer = ''
        mock_req.json = {'block_height': 800000}
        mock_prof.return_value = {'profile': {}}
        SpellbookRESTAPI.get_profile('1abc')
        mock_prof.assert_called_once_with('1abc', 800000)

    @patch('spellbookserver.response')
    @patch('spellbookserver.get_sul')
    @patch('decorators.get_last_explorer', return_value='blockstream')
    @patch('decorators.clear_explorer')
    @patch('decorators.set_explorer')
    @patch('spellbookserver.request')
    def test_get_sul(self, mock_req, mock_set, mock_clear, mock_last, mock_sul, mock_resp):
        mock_req.query.explorer = ''
        mock_req.json = {'confirmations': 6}
        mock_sul.return_value = {'sul': []}
        SpellbookRESTAPI.get_sul('1abc')
        mock_sul.assert_called_once_with('1abc', 6)


class TestLinkedListEndpoints:
    def _setup_linked_list_test(self, mock_fn, mock_req, mock_resp, fn_name):
        mock_req.query.explorer = ''
        mock_req.json = {'block_height': 800000, 'xpub': 'xpub123'}
        mock_fn.return_value = {'data': 'test'}
        return mock_fn

    @patch('spellbookserver.response')
    @patch('spellbookserver.get_lal')
    @patch('decorators.get_last_explorer', return_value='blockstream')
    @patch('decorators.clear_explorer')
    @patch('decorators.set_explorer')
    @patch('spellbookserver.request')
    def test_get_lal(self, mock_req, mock_set, mock_clear, mock_last, mock_lal, mock_resp):
        self._setup_linked_list_test(mock_lal, mock_req, mock_resp, 'lal')
        SpellbookRESTAPI.get_lal('1abc')
        mock_lal.assert_called_once_with('1abc', 'xpub123', 800000)

    @patch('spellbookserver.response')
    @patch('spellbookserver.get_lbl')
    @patch('decorators.get_last_explorer', return_value='blockstream')
    @patch('decorators.clear_explorer')
    @patch('decorators.set_explorer')
    @patch('spellbookserver.request')
    def test_get_lbl(self, mock_req, mock_set, mock_clear, mock_last, mock_lbl, mock_resp):
        self._setup_linked_list_test(mock_lbl, mock_req, mock_resp, 'lbl')
        SpellbookRESTAPI.get_lbl('1abc')
        mock_lbl.assert_called_once_with('1abc', 'xpub123', 800000)

    @patch('spellbookserver.response')
    @patch('spellbookserver.get_lrl')
    @patch('decorators.get_last_explorer', return_value='blockstream')
    @patch('decorators.clear_explorer')
    @patch('decorators.set_explorer')
    @patch('spellbookserver.request')
    def test_get_lrl(self, mock_req, mock_set, mock_clear, mock_last, mock_lrl, mock_resp):
        self._setup_linked_list_test(mock_lrl, mock_req, mock_resp, 'lrl')
        SpellbookRESTAPI.get_lrl('1abc')
        mock_lrl.assert_called_once_with('1abc', 'xpub123', 800000)

    @patch('spellbookserver.response')
    @patch('spellbookserver.get_lsl')
    @patch('decorators.get_last_explorer', return_value='blockstream')
    @patch('decorators.clear_explorer')
    @patch('decorators.set_explorer')
    @patch('spellbookserver.request')
    def test_get_lsl(self, mock_req, mock_set, mock_clear, mock_last, mock_lsl, mock_resp):
        self._setup_linked_list_test(mock_lsl, mock_req, mock_resp, 'lsl')
        SpellbookRESTAPI.get_lsl('1abc')
        mock_lsl.assert_called_once_with('1abc', 'xpub123', 800000)


class TestRandomAddressEndpoints:
    @patch('spellbookserver.response')
    @patch('spellbookserver.random_address_from_sil')
    @patch('decorators.get_last_explorer', return_value='blockstream')
    @patch('decorators.clear_explorer')
    @patch('decorators.set_explorer')
    @patch('spellbookserver.request')
    def test_get_random_address_from_sil(self, mock_req, mock_set, mock_clear, mock_last, mock_rand, mock_resp):
        mock_req.query.explorer = ''
        mock_req.json = {'rng_block_height': 800000, 'sil_block_height': 799999}
        mock_rand.return_value = {'address': '1xyz'}
        SpellbookRESTAPI.get_random_address_from_sil('1abc')
        mock_rand.assert_called_once_with(address='1abc', sil_block_height=799999, rng_block_height=800000)

    @patch('spellbookserver.response')
    @patch('spellbookserver.random_address_from_lbl')
    @patch('decorators.get_last_explorer', return_value='blockstream')
    @patch('decorators.clear_explorer')
    @patch('decorators.set_explorer')
    @patch('spellbookserver.request')
    def test_get_random_address_from_lbl(self, mock_req, mock_set, mock_clear, mock_last, mock_rand, mock_resp):
        mock_req.query.explorer = ''
        mock_req.json = {'rng_block_height': 800000, 'sil_block_height': 799999, 'xpub': 'xpub123'}
        mock_rand.return_value = {'address': '1xyz'}
        SpellbookRESTAPI.get_random_address_from_lbl('1abc')
        mock_rand.assert_called_once_with(address='1abc', xpub='xpub123', sil_block_height=799999, rng_block_height=800000)

    @patch('spellbookserver.response')
    @patch('spellbookserver.random_address_from_lrl')
    @patch('decorators.get_last_explorer', return_value='blockstream')
    @patch('decorators.clear_explorer')
    @patch('decorators.set_explorer')
    @patch('spellbookserver.request')
    def test_get_random_address_from_lrl(self, mock_req, mock_set, mock_clear, mock_last, mock_rand, mock_resp):
        mock_req.query.explorer = ''
        mock_req.json = {'rng_block_height': 800000, 'sil_block_height': 799999, 'xpub': 'xpub123'}
        mock_rand.return_value = {'address': '1xyz'}
        SpellbookRESTAPI.get_random_address_from_lrl('1abc')
        mock_rand.assert_called_once_with(address='1abc', xpub='xpub123', sil_block_height=799999, rng_block_height=800000)

    @patch('spellbookserver.response')
    @patch('spellbookserver.random_address_from_lsl')
    @patch('decorators.get_last_explorer', return_value='blockstream')
    @patch('decorators.clear_explorer')
    @patch('decorators.set_explorer')
    @patch('spellbookserver.request')
    def test_get_random_address_from_lsl(self, mock_req, mock_set, mock_clear, mock_last, mock_rand, mock_resp):
        mock_req.query.explorer = ''
        mock_req.json = {'rng_block_height': 800000, 'sil_block_height': 799999, 'xpub': 'xpub123'}
        mock_rand.return_value = {'address': '1xyz'}
        SpellbookRESTAPI.get_random_address_from_lsl('1abc')
        mock_rand.assert_called_once_with(address='1abc', xpub='xpub123', sil_block_height=799999, rng_block_height=800000)


class TestRequireJsonFieldHelpers:
    @patch('spellbookserver.request')
    def test_require_json_field_returns_value(self, mock_req):
        mock_req.json = {'a': 'b'}
        assert _require_json_field('a') == 'b'

    @patch('spellbookserver.request')
    def test_require_json_field_casts_value(self, mock_req):
        mock_req.json = {'n': '5'}
        assert _require_json_field('n', int) == 5

    @patch('spellbookserver.request')
    def test_require_json_field_missing_body(self, mock_req):
        mock_req.json = None
        with pytest.raises(ValueError, match='Missing required field: x'):
            _require_json_field('x')

    @patch('spellbookserver.request')
    def test_require_json_field_non_dict_body(self, mock_req):
        mock_req.json = ['not', 'a', 'dict']
        with pytest.raises(ValueError):
            _require_json_field('x')

    @patch('spellbookserver.request')
    def test_require_json_field_missing_key(self, mock_req):
        mock_req.json = {'other': 1}
        with pytest.raises(ValueError, match='Missing required field: x'):
            _require_json_field('x')

    @patch('spellbookserver.request')
    def test_require_json_field_cast_error_propagates(self, mock_req):
        mock_req.json = {'n': 'abc'}
        with pytest.raises(ValueError):
            _require_json_field('n', int)

    @patch('spellbookserver.request')
    def test_require_xpub_field_valid(self, mock_req):
        mock_req.json = {'xpub': 'xpub661MyMwAqRbc'}
        assert _require_xpub_field() == 'xpub661MyMwAqRbc'

    @patch('spellbookserver.request')
    def test_require_xpub_field_invalid(self, mock_req):
        mock_req.json = {'xpub': 'notanxpub'}
        with pytest.raises(ValueError, match='Invalid xpub'):
            _require_xpub_field()

    @patch('spellbookserver.request')
    def test_require_xpub_field_missing(self, mock_req):
        mock_req.json = {'other': 1}
        with pytest.raises(ValueError, match='Missing required field: xpub'):
            _require_xpub_field()


class TestRequestDataHelper:
    @patch('spellbookserver.request')
    def test_non_dict_json_returns_empty(self, mock_req):
        mock_req.json = []
        mock_req.query = {}
        assert _request_data() == {}

    @patch('spellbookserver.request')
    def test_non_dict_json_with_query(self, mock_req):
        mock_req.json = 'a string'
        mock_req.query = {'key': 'val'}
        assert _request_data() == {'key': 'val'}

    @patch('spellbookserver.request')
    def test_dict_json_merged_with_query(self, mock_req):
        mock_req.json = {'a': 1, 'b': 2}
        mock_req.query = {'c': 3}
        assert _request_data() == {'a': 1, 'b': 2, 'c': 3}

    @patch('spellbookserver.request')
    def test_query_overrides_json(self, mock_req):
        mock_req.json = {'param': 'from_json'}
        mock_req.query = {'param': 'from_query'}
        assert _request_data() == {'param': 'from_query'}

    @patch('spellbookserver.request')
    def test_allowed_keys_filters(self, mock_req):
        mock_req.json = {'a': 1, 'b': 2}
        mock_req.query = {'c': 3}
        assert _request_data(allowed_keys={'a', 'c'}) == {'a': 1, 'c': 3}


class TestInputEndpointsValidation:
    @patch('spellbookserver.response')
    @patch('spellbookserver.get_sil')
    @patch('decorators.get_last_explorer', return_value='blockstream')
    @patch('decorators.clear_explorer')
    @patch('decorators.set_explorer')
    @patch('spellbookserver.request')
    def test_get_sil_missing_body(self, mock_req, mock_set, mock_clear, mock_last, mock_sil, mock_resp):
        mock_req.query.explorer = ''
        mock_req.json = None
        with pytest.raises(ValueError):
            SpellbookRESTAPI.get_sil('1abc')
        mock_sil.assert_not_called()

    @patch('spellbookserver.response')
    @patch('spellbookserver.get_sil')
    @patch('decorators.get_last_explorer', return_value='blockstream')
    @patch('decorators.clear_explorer')
    @patch('decorators.set_explorer')
    @patch('spellbookserver.request')
    def test_get_sil_missing_key(self, mock_req, mock_set, mock_clear, mock_last, mock_sil, mock_resp):
        mock_req.query.explorer = ''
        mock_req.json = {'other': 1}
        with pytest.raises(ValueError):
            SpellbookRESTAPI.get_sil('1abc')
        mock_sil.assert_not_called()

    @patch('spellbookserver.response')
    @patch('spellbookserver.get_sil')
    @patch('decorators.get_last_explorer', return_value='blockstream')
    @patch('decorators.clear_explorer')
    @patch('decorators.set_explorer')
    @patch('spellbookserver.request')
    def test_get_sil_non_int(self, mock_req, mock_set, mock_clear, mock_last, mock_sil, mock_resp):
        mock_req.query.explorer = ''
        mock_req.json = {'block_height': 'abc'}
        with pytest.raises(ValueError):
            SpellbookRESTAPI.get_sil('1abc')
        mock_sil.assert_not_called()

    @patch('spellbookserver.response')
    @patch('spellbookserver.get_profile')
    @patch('decorators.get_last_explorer', return_value='blockstream')
    @patch('decorators.clear_explorer')
    @patch('decorators.set_explorer')
    @patch('spellbookserver.request')
    def test_get_profile_missing_body(self, mock_req, mock_set, mock_clear, mock_last, mock_profile, mock_resp):
        mock_req.query.explorer = ''
        mock_req.json = None
        with pytest.raises(ValueError):
            SpellbookRESTAPI.get_profile('1abc')
        mock_profile.assert_not_called()

    @patch('spellbookserver.response')
    @patch('spellbookserver.get_sul')
    @patch('decorators.get_last_explorer', return_value='blockstream')
    @patch('decorators.clear_explorer')
    @patch('decorators.set_explorer')
    @patch('spellbookserver.request')
    def test_get_sul_missing_key(self, mock_req, mock_set, mock_clear, mock_last, mock_sul, mock_resp):
        mock_req.query.explorer = ''
        mock_req.json = {'block_height': 1}
        with pytest.raises(ValueError):
            SpellbookRESTAPI.get_sul('1abc')
        mock_sul.assert_not_called()

    @patch('spellbookserver.response')
    @patch('spellbookserver.get_lal')
    @patch('decorators.get_last_explorer', return_value='blockstream')
    @patch('decorators.clear_explorer')
    @patch('decorators.set_explorer')
    @patch('spellbookserver.request')
    def test_get_lal_invalid_xpub(self, mock_req, mock_set, mock_clear, mock_last, mock_lal, mock_resp):
        mock_req.query.explorer = ''
        mock_req.json = {'block_height': 800000, 'xpub': 'bad'}
        with pytest.raises(ValueError):
            SpellbookRESTAPI.get_lal('1abc')
        mock_lal.assert_not_called()

    @patch('spellbookserver.response')
    @patch('spellbookserver.get_lbl')
    @patch('decorators.get_last_explorer', return_value='blockstream')
    @patch('decorators.clear_explorer')
    @patch('decorators.set_explorer')
    @patch('spellbookserver.request')
    def test_get_lbl_missing_xpub(self, mock_req, mock_set, mock_clear, mock_last, mock_lbl, mock_resp):
        mock_req.query.explorer = ''
        mock_req.json = {'block_height': 800000}
        with pytest.raises(ValueError):
            SpellbookRESTAPI.get_lbl('1abc')
        mock_lbl.assert_not_called()

    @patch('spellbookserver.response')
    @patch('spellbookserver.get_lrl')
    @patch('decorators.get_last_explorer', return_value='blockstream')
    @patch('decorators.clear_explorer')
    @patch('decorators.set_explorer')
    @patch('spellbookserver.request')
    def test_get_lrl_missing_body(self, mock_req, mock_set, mock_clear, mock_last, mock_lrl, mock_resp):
        mock_req.query.explorer = ''
        mock_req.json = None
        with pytest.raises(ValueError):
            SpellbookRESTAPI.get_lrl('1abc')
        mock_lrl.assert_not_called()

    @patch('spellbookserver.response')
    @patch('spellbookserver.get_lsl')
    @patch('decorators.get_last_explorer', return_value='blockstream')
    @patch('decorators.clear_explorer')
    @patch('decorators.set_explorer')
    @patch('spellbookserver.request')
    def test_get_lsl_invalid_xpub(self, mock_req, mock_set, mock_clear, mock_last, mock_lsl, mock_resp):
        mock_req.query.explorer = ''
        mock_req.json = {'block_height': 1, 'xpub': 'nope'}
        with pytest.raises(ValueError):
            SpellbookRESTAPI.get_lsl('1abc')
        mock_lsl.assert_not_called()

    @patch('spellbookserver.response')
    @patch('spellbookserver.random_address_from_sil')
    @patch('decorators.get_last_explorer', return_value='blockstream')
    @patch('decorators.clear_explorer')
    @patch('decorators.set_explorer')
    @patch('spellbookserver.request')
    def test_get_random_address_from_sil_missing_key(self, mock_req, mock_set, mock_clear, mock_last, mock_rand, mock_resp):
        mock_req.query.explorer = ''
        mock_req.json = {'rng_block_height': 1}
        with pytest.raises(ValueError):
            SpellbookRESTAPI.get_random_address_from_sil('1abc')
        mock_rand.assert_not_called()

    @patch('spellbookserver.response')
    @patch('spellbookserver.random_address_from_lbl')
    @patch('decorators.get_last_explorer', return_value='blockstream')
    @patch('decorators.clear_explorer')
    @patch('decorators.set_explorer')
    @patch('spellbookserver.request')
    def test_get_random_address_from_lbl_invalid_xpub(self, mock_req, mock_set, mock_clear, mock_last, mock_rand, mock_resp):
        mock_req.query.explorer = ''
        mock_req.json = {'rng_block_height': 1, 'sil_block_height': 2, 'xpub': 'bad'}
        with pytest.raises(ValueError):
            SpellbookRESTAPI.get_random_address_from_lbl('1abc')
        mock_rand.assert_not_called()

    @patch('spellbookserver.response')
    @patch('spellbookserver.random_address_from_lrl')
    @patch('decorators.get_last_explorer', return_value='blockstream')
    @patch('decorators.clear_explorer')
    @patch('decorators.set_explorer')
    @patch('spellbookserver.request')
    def test_get_random_address_from_lrl_missing_body(self, mock_req, mock_set, mock_clear, mock_last, mock_rand, mock_resp):
        mock_req.query.explorer = ''
        mock_req.json = None
        with pytest.raises(ValueError):
            SpellbookRESTAPI.get_random_address_from_lrl('1abc')
        mock_rand.assert_not_called()

    @patch('spellbookserver.response')
    @patch('spellbookserver.random_address_from_lsl')
    @patch('decorators.get_last_explorer', return_value='blockstream')
    @patch('decorators.clear_explorer')
    @patch('decorators.set_explorer')
    @patch('spellbookserver.request')
    def test_get_random_address_from_lsl_invalid_xpub(self, mock_req, mock_set, mock_clear, mock_last, mock_rand, mock_resp):
        mock_req.query.explorer = ''
        mock_req.json = {'rng_block_height': 1, 'sil_block_height': 2, 'xpub': 'bad'}
        with pytest.raises(ValueError):
            SpellbookRESTAPI.get_random_address_from_lsl('1abc')
        mock_rand.assert_not_called()


class TestTriggerEndpoints:
    @patch('spellbookserver.response')
    @patch('spellbookserver.get_triggers')
    def test_get_triggers_with_data(self, mock_get, mock_resp):
        mock_get.return_value = {'trig1': {}}
        result = SpellbookRESTAPI.get_triggers()
        assert 'trig1' in result

    @patch('spellbookserver.response')
    @patch('spellbookserver.get_triggers')
    def test_get_triggers_none(self, mock_get, mock_resp):
        mock_get.return_value = None
        result = SpellbookRESTAPI.get_triggers()
        assert 'error' in result

    @patch('spellbookserver.response')
    @patch('spellbookserver.get_trigger_config')
    def test_get_trigger_found(self, mock_get, mock_resp):
        mock_get.return_value = {'type': 'Manual'}
        with patch('decorators.check_authentication') as mock_dec:
            mock_dec.return_value = 'OK'
            result = SpellbookRESTAPI.get_trigger('trig1')
            assert result['type'] == 'Manual'

    @patch('spellbookserver.response')
    @patch('spellbookserver.get_trigger_config')
    def test_get_trigger_not_found(self, mock_get, mock_resp):
        mock_get.return_value = None
        with patch('decorators.check_authentication') as mock_dec:
            mock_dec.return_value = 'OK'
            result = SpellbookRESTAPI.get_trigger('nope')
            assert 'error' in result

    @patch('spellbookserver.response')
    @patch('spellbookserver.save_trigger')
    @patch('spellbookserver.request')
    def test_save_trigger(self, mock_req, mock_save, mock_resp):
        with patch('decorators.check_authentication') as mock_dec:
            mock_dec.return_value = 'OK'
            mock_req.json = {'type': 'Manual'}
            mock_save.return_value = {'success': True}
            SpellbookRESTAPI.save_trigger('trig1')
            mock_save.assert_called_once_with('trig1', type='Manual')

    @patch('spellbookserver.response')
    @patch('spellbookserver.save_trigger')
    @patch('spellbookserver.request')
    def test_save_trigger_non_dict_json(self, mock_req, mock_save, mock_resp):
        with patch('decorators.check_authentication') as mock_dec:
            mock_dec.return_value = 'OK'
            mock_req.json = []
            mock_save.return_value = {'success': True}
            SpellbookRESTAPI.save_trigger('trig1')
            mock_save.assert_called_once_with('trig1')

    @patch('spellbookserver.response')
    @patch('spellbookserver.delete_trigger')
    def test_delete_trigger(self, mock_del, mock_resp):
        with patch('decorators.check_authentication') as mock_dec:
            mock_dec.return_value = 'OK'
            mock_del.return_value = {'success': True}
            SpellbookRESTAPI.delete_trigger('trig1')
            mock_del.assert_called_once_with('trig1')

    @patch('spellbookserver.response')
    @patch('spellbookserver.activate_trigger')
    def test_activate_trigger(self, mock_act, mock_resp):
        with patch('decorators.check_authentication') as mock_dec:
            mock_dec.return_value = 'OK'
            mock_act.return_value = {'success': True}
            SpellbookRESTAPI.activate_trigger('trig1')
            mock_act.assert_called_once_with('trig1')

    @patch('spellbookserver.response')
    @patch('spellbookserver.verify_signed_message')
    @patch('spellbookserver.request')
    def test_verify_signed_message(self, mock_req, mock_verify, mock_resp):
        mock_req.json = {'message': 'hello', 'signature': 'sig123'}
        mock_req.query = {}
        mock_verify.return_value = {'valid': True}
        result = SpellbookRESTAPI.verify_signed_message('trig1')
        assert result['valid'] is True

    @patch('spellbookserver.response')
    @patch('spellbookserver.verify_signed_message')
    @patch('spellbookserver.request')
    def test_verify_signed_message_no_json(self, mock_req, mock_verify, mock_resp):
        mock_req.json = None
        mock_req.query = {}
        mock_verify.return_value = {'valid': False}
        result = SpellbookRESTAPI.verify_signed_message('trig1')
        assert result['valid'] is False

    @patch('spellbookserver.response')
    @patch('spellbookserver.verify_signed_message')
    @patch('spellbookserver.request')
    def test_verify_signed_message_non_dict_json(self, mock_req, mock_verify, mock_resp):
        mock_req.json = []
        mock_req.query = {}
        mock_verify.return_value = {'valid': True}
        result = SpellbookRESTAPI.verify_signed_message('trig1')
        assert result['valid'] is True
        mock_verify.assert_called_once_with('trig1')

    @patch('spellbookserver.response')
    @patch('spellbookserver.verify_signed_message')
    @patch('spellbookserver.request')
    def test_verify_signed_message_ignores_unknown_keys(self, mock_req, mock_verify, mock_resp):
        mock_req.json = {'address': 'addr', 'message': 'hello', 'signature': 'sig123', 'data': 'd', 'ipfs_object': 'ipfs', 'unknown_key': 'x'}
        mock_req.query = {'another_unknown': 'y'}
        mock_verify.return_value = {'valid': True}
        result = SpellbookRESTAPI.verify_signed_message('trig1')
        assert result['valid'] is True
        mock_verify.assert_called_once_with('trig1', address='addr', message='hello', signature='sig123', data='d', ipfs_object='ipfs')

    @patch('spellbookserver.response')
    @patch('spellbookserver.sign_message')
    @patch('spellbookserver.request')
    def test_sign_message(self, mock_req, mock_sign, mock_resp):
        with patch('decorators.check_authentication') as mock_dec:
            mock_dec.return_value = 'OK'
            mock_req.json = {'message': 'hello'}
            mock_sign.return_value = {'signature': 'abc'}
            SpellbookRESTAPI.sign_message()
            mock_sign.assert_called_once_with(message='hello')

    @patch('spellbookserver.response')
    @patch('spellbookserver.sign_message')
    @patch('spellbookserver.request')
    def test_sign_message_does_not_log_private_key(self, mock_req, mock_sign, mock_resp):
        with patch('decorators.check_authentication') as mock_dec:
            mock_dec.return_value = 'OK'
            mock_req.json = {'address': '1abc', 'message': 'hello', 'private_key': 'SENSITIVE_PRIVATE_KEY_VALUE'}
            mock_sign.return_value = {'signature': 'abc'}
            with patch('spellbookserver.LOG') as mock_log:
                SpellbookRESTAPI.sign_message()
            logged = repr(mock_log.info.call_args_list)
            assert 'SENSITIVE_PRIVATE_KEY_VALUE' not in logged
            mock_sign.assert_called_once_with(address='1abc', message='hello', private_key='SENSITIVE_PRIVATE_KEY_VALUE')


class TestHttpRequestEndpoints:
    @patch('spellbookserver.response')
    @patch('spellbookserver.http_get_request')
    @patch('spellbookserver.request')
    def test_http_get_request(self, mock_req, mock_get, mock_resp):
        mock_req.json = {'key': 'val'}
        mock_req.query = {}
        mock_get.return_value = {'data': 'ok'}
        SpellbookRESTAPI.http_get_request('trig1')
        mock_get.assert_called_once_with('trig1', key='val')

    @patch('spellbookserver.response')
    @patch('spellbookserver.http_post_request')
    @patch('spellbookserver.request')
    def test_http_post_request(self, mock_req, mock_post, mock_resp):
        mock_req.json = {'key': 'val'}
        mock_req.query = {}
        mock_post.return_value = {'data': 'ok'}
        SpellbookRESTAPI.http_post_request('trig1')
        mock_post.assert_called_once_with('trig1', key='val')

    @patch('spellbookserver.response')
    @patch('spellbookserver.http_delete_request')
    @patch('spellbookserver.request')
    def test_http_delete_request(self, mock_req, mock_del, mock_resp):
        mock_req.json = {'key': 'val'}
        mock_req.query = {}
        mock_del.return_value = {'data': 'ok'}
        SpellbookRESTAPI.http_delete_request('trig1')
        mock_del.assert_called_once_with('trig1', key='val')

    @patch('spellbookserver.response')
    @patch('spellbookserver.http_options_request')
    @patch('spellbookserver.request')
    def test_http_options_request(self, mock_req, mock_opt, mock_resp):
        mock_req.json = {'key': 'val'}
        mock_req.query = {}
        mock_opt.return_value = {'data': 'ok'}
        SpellbookRESTAPI.http_options_request('trig1')
        mock_opt.assert_called_once_with('trig1', key='val')

    @patch('spellbookserver.response')
    @patch('spellbookserver.http_get_request')
    @patch('spellbookserver.request')
    def test_html_request(self, mock_req, mock_get, mock_resp):
        mock_req.json = None
        mock_req.query = {}
        mock_get.return_value = '<html>ok</html>'
        result = SpellbookRESTAPI.html_request('trig1')
        assert result == '<html>ok</html>'
        assert mock_resp.content_type == 'text/html'

    @patch('spellbookserver.response')
    @patch('spellbookserver.http_get_request')
    @patch('spellbookserver.request')
    def test_http_request_with_query_params(self, mock_req, mock_get, mock_resp):
        """Test that query string params are merged into data."""
        mock_req.json = None
        mock_req.query = {'param1': 'val1'}
        mock_get.return_value = {'ok': True}
        SpellbookRESTAPI.http_get_request('trig1')
        mock_get.assert_called_once_with('trig1', param1='val1')

    @patch('spellbookserver.response')
    @patch('spellbookserver.http_get_request')
    @patch('spellbookserver.request')
    def test_http_request_query_overrides_json(self, mock_req, mock_get, mock_resp):
        """Test that query string params override json body params."""
        mock_req.json = {'param1': 'from_json'}
        mock_req.query = {'param1': 'from_query'}
        mock_get.return_value = {'ok': True}
        SpellbookRESTAPI.http_get_request('trig1')
        mock_get.assert_called_once_with('trig1', param1='from_query')

    @patch('spellbookserver.response')
    @patch('spellbookserver.http_get_request')
    @patch('spellbookserver.request')
    def test_http_get_request_non_dict_json(self, mock_req, mock_get, mock_resp):
        mock_req.json = []
        mock_req.query = {}
        mock_get.return_value = {'data': 'ok'}
        SpellbookRESTAPI.http_get_request('trig1')
        mock_get.assert_called_once_with('trig1')

    @patch('spellbookserver.response')
    @patch('spellbookserver.http_get_request')
    @patch('spellbookserver.request')
    def test_http_get_request_string_json(self, mock_req, mock_get, mock_resp):
        mock_req.json = 'a string'
        mock_req.query = {}
        mock_get.return_value = {'data': 'ok'}
        SpellbookRESTAPI.http_get_request('trig1')
        mock_get.assert_called_once_with('trig1')

    @patch('spellbookserver.response')
    @patch('spellbookserver.http_post_request')
    @patch('spellbookserver.request')
    def test_http_post_request_non_dict_json(self, mock_req, mock_post, mock_resp):
        mock_req.json = []
        mock_req.query = {}
        mock_post.return_value = {'data': 'ok'}
        SpellbookRESTAPI.http_post_request('trig1')
        mock_post.assert_called_once_with('trig1')

    @patch('spellbookserver.response')
    @patch('spellbookserver.http_delete_request')
    @patch('spellbookserver.request')
    def test_http_delete_request_non_dict_json(self, mock_req, mock_del, mock_resp):
        mock_req.json = []
        mock_req.query = {}
        mock_del.return_value = {'data': 'ok'}
        SpellbookRESTAPI.http_delete_request('trig1')
        mock_del.assert_called_once_with('trig1')

    @patch('spellbookserver.response')
    @patch('spellbookserver.http_options_request')
    @patch('spellbookserver.request')
    def test_http_options_request_non_dict_json(self, mock_req, mock_opt, mock_resp):
        mock_req.json = []
        mock_req.query = {}
        mock_opt.return_value = {'data': 'ok'}
        SpellbookRESTAPI.http_options_request('trig1')
        mock_opt.assert_called_once_with('trig1')

    @patch('spellbookserver.response')
    @patch('spellbookserver.http_get_request')
    @patch('spellbookserver.request')
    def test_html_request_non_dict_json(self, mock_req, mock_get, mock_resp):
        mock_req.json = []
        mock_req.query = {}
        mock_get.return_value = '<html>ok</html>'
        result = SpellbookRESTAPI.html_request('trig1')
        assert result == '<html>ok</html>'
        mock_get.assert_called_once_with('trig1')


class TestQrEndpoint:
    @patch('spellbookserver.response')
    @patch('spellbookserver.generate_qr')
    @patch('spellbookserver.request')
    def test_qr_with_json(self, mock_req, mock_qr, mock_resp):
        mock_req.json = {'data': 'test'}
        mock_req.query = {}
        mock_qr.return_value = b'png_data'
        result = SpellbookRESTAPI.qr()
        assert result == b'png_data'
        assert mock_resp.content_type == 'image/png'

    @patch('spellbookserver.response')
    @patch('spellbookserver.generate_qr')
    @patch('spellbookserver.request')
    def test_qr_with_query(self, mock_req, mock_qr, mock_resp):
        mock_req.json = None
        mock_req.query = {'message': 'hello'}
        mock_qr.return_value = b'png_data'
        SpellbookRESTAPI.qr()
        mock_qr.assert_called_once_with(message='hello')

    @patch('spellbookserver.response')
    @patch('spellbookserver.generate_qr')
    @patch('spellbookserver.request')
    def test_qr_non_dict_json(self, mock_req, mock_qr, mock_resp):
        mock_req.json = []
        mock_req.query = {}
        mock_qr.return_value = b'png_data'
        result = SpellbookRESTAPI.qr()
        assert result == b'png_data'
        mock_qr.assert_called_once_with()

    @patch('spellbookserver.response')
    @patch('spellbookserver.generate_qr')
    @patch('spellbookserver.request')
    def test_qr_ignores_unknown_keys(self, mock_req, mock_qr, mock_resp):
        mock_req.json = {'message': 'hello', 'border': 2, 'box_size': 32, 'error': 'M', 'version': 5, 'unknown_key': 'x'}
        mock_req.query = {'another_unknown': 'y'}
        mock_qr.return_value = b'png_data'
        result = SpellbookRESTAPI.qr()
        assert result == b'png_data'
        mock_qr.assert_called_once_with(message='hello', border=2, box_size=32, error='M', version=5)


class TestActionEndpoints:
    @patch('spellbookserver.response')
    @patch('spellbookserver.get_actions')
    def test_get_actions_with_data(self, mock_get, mock_resp):
        mock_get.return_value = {'act1': {}}
        result = SpellbookRESTAPI.get_actions()
        assert 'act1' in result

    @patch('spellbookserver.response')
    @patch('spellbookserver.get_actions')
    def test_get_actions_none(self, mock_get, mock_resp):
        mock_get.return_value = None
        result = SpellbookRESTAPI.get_actions()
        assert 'error' in result

    @patch('spellbookserver.response')
    @patch('spellbookserver.get_action_config')
    def test_get_action_found(self, mock_get, mock_resp):
        with patch('decorators.check_authentication') as mock_dec:
            mock_dec.return_value = 'OK'
            mock_get.return_value = {'type': 'Command'}
            result = SpellbookRESTAPI.get_action('act1')
            assert result['type'] == 'Command'

    @patch('spellbookserver.response')
    @patch('spellbookserver.get_action_config')
    def test_get_action_redacts_secret_before_activation(self, mock_get, mock_resp):
        with patch('decorators.check_authentication') as mock_dec:
            mock_dec.return_value = 'OK'
            mock_get.return_value = {
                'id': 'secret_action',
                'action_type': 'RevealSecret',
                'reveal_text': 'secret text',
                'reveal_link': 'http://example.com',
                'allow_reveal': False,
            }
            result = SpellbookRESTAPI.get_action('secret_action')
            assert 'reveal_text' not in result
            assert 'reveal_link' not in result
            assert result['allow_reveal'] is False
            assert result['action_type'] == 'RevealSecret'

    @patch('spellbookserver.response')
    @patch('spellbookserver.get_action_config')
    def test_get_action_reveals_after_activation(self, mock_get, mock_resp):
        with patch('decorators.check_authentication') as mock_dec:
            mock_dec.return_value = 'OK'
            mock_get.return_value = {
                'id': 'secret_action',
                'action_type': 'RevealSecret',
                'reveal_text': 'secret text',
                'reveal_link': 'http://example.com',
                'allow_reveal': True,
            }
            result = SpellbookRESTAPI.get_action('secret_action')
            assert result['reveal_text'] == 'secret text'
            assert result['reveal_link'] == 'http://example.com'

    @patch('spellbookserver.response')
    @patch('spellbookserver.get_action_config')
    def test_get_action_not_found(self, mock_get, mock_resp):
        with patch('decorators.check_authentication') as mock_dec:
            mock_dec.return_value = 'OK'
            mock_get.return_value = None
            result = SpellbookRESTAPI.get_action('nope')
            assert 'error' in result

    @patch('spellbookserver.response')
    @patch('spellbookserver.save_action')
    @patch('spellbookserver.request')
    def test_save_action(self, mock_req, mock_save, mock_resp):
        with patch('decorators.check_authentication') as mock_dec:
            mock_dec.return_value = 'OK'
            mock_req.json = {'type': 'Command'}
            mock_save.return_value = {'success': True}
            SpellbookRESTAPI.save_action('act1')
            mock_save.assert_called_once_with('act1', type='Command')

    @patch('spellbookserver.response')
    @patch('spellbookserver.save_action')
    @patch('spellbookserver.request')
    def test_save_action_non_dict_json(self, mock_req, mock_save, mock_resp):
        with patch('decorators.check_authentication') as mock_dec:
            mock_dec.return_value = 'OK'
            mock_req.json = []
            mock_save.return_value = {'success': True}
            SpellbookRESTAPI.save_action('act1')
            mock_save.assert_called_once_with('act1')

    @patch('spellbookserver.response')
    @patch('spellbookserver.delete_action')
    def test_delete_action(self, mock_del, mock_resp):
        with patch('decorators.check_authentication') as mock_dec:
            mock_dec.return_value = 'OK'
            mock_del.return_value = {'success': True}
            SpellbookRESTAPI.delete_action('act1')
            mock_del.assert_called_once_with('act1')

    @patch('spellbookserver.response')
    @patch('spellbookserver.run_action')
    def test_run_action(self, mock_run, mock_resp):
        with patch('decorators.check_authentication') as mock_dec:
            mock_dec.return_value = 'OK'
            mock_run.return_value = {'result': 'ok'}
            SpellbookRESTAPI.run_action('act1')
            mock_run.assert_called_once_with('act1')

    @patch('spellbookserver.response')
    @patch('spellbookserver.get_reveal')
    def test_get_reveal(self, mock_reveal, mock_resp):
        with patch('decorators.check_authentication') as mock_dec:
            mock_dec.return_value = 'OK'
            mock_reveal.return_value = {'secret': 's3cr3t'}
            result = SpellbookRESTAPI.get_reveal('act1')
            assert result['secret'] == 's3cr3t'

    @patch('spellbookserver.response')
    @patch('spellbookserver.get_reveal')
    def test_get_reveal_requires_authentication(self, mock_reveal, mock_resp):
        with patch('decorators.check_authentication') as mock_dec:
            mock_dec.return_value = 'No api key supplied'
            result = SpellbookRESTAPI.get_reveal('act1')
            assert 'error' in result
            mock_reveal.assert_not_called()


class TestLogsEndpoint:
    @patch('spellbookserver.response')
    @patch('spellbookserver.get_logs')
    def test_get_logs(self, mock_get_logs, mock_resp):
        with patch('decorators.check_authentication') as mock_dec:
            mock_dec.return_value = 'OK'
            mock_get_logs.return_value = ['log1', 'log2']
            SpellbookRESTAPI.get_logs('error')
            mock_get_logs.assert_called_once_with(filter_string='error')


class TestFileDownload:
    @patch('spellbookserver.response')
    @patch('spellbookserver.file_download')
    @patch('spellbookserver.request')
    def test_file_download(self, mock_req, mock_dl, mock_resp):
        mock_req.json = {'key': 'val'}
        mock_req.query = {}
        mock_dl.return_value = b'file_data'
        result = SpellbookRESTAPI.file_download('trig1')
        assert result == b'file_data'
        assert mock_resp.content_type == 'image/png'

    @patch('spellbookserver.response')
    @patch('spellbookserver.file_download')
    @patch('spellbookserver.request')
    def test_file_download_non_dict_json(self, mock_req, mock_dl, mock_resp):
        mock_req.json = []
        mock_req.query = {}
        mock_dl.return_value = b'file_data'
        result = SpellbookRESTAPI.file_download('trig1')
        assert result == b'file_data'
        mock_dl.assert_called_once_with('trig1')


class TestCheckTriggers:
    @patch('spellbookserver.response')
    @patch('spellbookserver.check_triggers')
    @patch('decorators.get_last_explorer', return_value='blockstream')
    @patch('decorators.clear_explorer')
    @patch('decorators.set_explorer')
    @patch('spellbookserver.request')
    def test_check_trigger(self, mock_req, mock_set, mock_clear, mock_last, mock_check, mock_resp):
        with patch('decorators.check_authentication') as mock_dec:
            mock_dec.return_value = 'OK'
            mock_req.query.explorer = ''
            mock_check.return_value = {'triggered': True}
            SpellbookRESTAPI.check_trigger('trig1')
            mock_check.assert_called_once_with('trig1')

    @patch('spellbookserver.response')
    @patch('spellbookserver.check_triggers')
    @patch('decorators.get_last_explorer', return_value='blockstream')
    @patch('decorators.clear_explorer')
    @patch('decorators.set_explorer')
    @patch('spellbookserver.request')
    def test_check_all_triggers(self, mock_req, mock_set, mock_clear, mock_last, mock_check, mock_resp):
        with patch('decorators.check_authentication') as mock_dec:
            mock_dec.return_value = 'OK'
            mock_req.query.explorer = ''
            mock_check.return_value = {'triggered': []}
            SpellbookRESTAPI.check_all_triggers()
            mock_check.assert_called_once_with()


class TestUploadFile:
    @patch('spellbookserver.response')
    @patch('spellbookserver.get_enable_uploads', return_value=False)
    @patch('spellbookserver.LOG')
    def test_upload_disabled(self, mock_log, mock_enable, mock_resp):
        result = SpellbookRESTAPI.upload_file()
        assert 'error' in result
        assert mock_resp.status == 403

    @patch('spellbookserver.response')
    @patch('spellbookserver.get_enable_uploads', return_value=True)
    @patch('spellbookserver.get_uploads_dir', return_value='/tmp/uploads')
    @patch('spellbookserver.os.path.exists', return_value=False)
    @patch('spellbookserver.os.makedirs')
    @patch('spellbookserver.request')
    @patch('spellbookserver.LOG')
    def test_upload_no_file(self, mock_log, mock_req, mock_makedirs, mock_exists, mock_dir, mock_enable, mock_resp):
        mock_req.files.get.return_value = None
        result = SpellbookRESTAPI.upload_file()
        assert 'error' in result
        assert mock_resp.status == 400

    @patch('spellbookserver.response')
    @patch('spellbookserver.get_enable_uploads', return_value=True)
    @patch('spellbookserver.get_uploads_dir', return_value='/tmp/uploads')
    @patch('spellbookserver.os.path.exists', return_value=True)
    @patch('spellbookserver.request')
    @patch('spellbookserver.get_allowed_extensions', return_value='jpg,jpeg,png')
    @patch('spellbookserver.LOG')
    def test_upload_bad_extension(self, mock_log, mock_ext, mock_req, mock_exists, mock_dir, mock_enable, mock_resp):
        mock_file = MagicMock()
        mock_file.filename = 'test.exe'
        mock_req.files.get.return_value = mock_file
        result = SpellbookRESTAPI.upload_file()
        assert 'error' in result
        assert mock_resp.status == 403

    @patch('spellbookserver.response')
    @patch('spellbookserver.get_enable_uploads', return_value=True)
    @patch('spellbookserver.get_uploads_dir', return_value='/tmp/uploads')
    @patch('spellbookserver.os.path.exists', return_value=True)
    @patch('spellbookserver.request')
    @patch('spellbookserver.get_allowed_extensions', return_value='jpg,jpeg,png')
    @patch('spellbookserver.magic.Magic')
    @patch('spellbookserver.LOG')
    def test_upload_bad_mime_type(self, mock_log, mock_magic_cls, mock_ext, mock_req, mock_exists, mock_dir, mock_enable, mock_resp):
        mock_file = MagicMock()
        mock_file.filename = 'test.jpg'
        mock_file.file.read.return_value = b'fake_data'
        mock_req.files.get.return_value = mock_file
        mock_mime = MagicMock()
        mock_mime.from_buffer.return_value = 'application/exe'
        mock_magic_cls.return_value = mock_mime
        result = SpellbookRESTAPI.upload_file()
        assert 'error' in result
        assert mock_resp.status == 403

    @patch('spellbookserver.response')
    @patch('spellbookserver.get_enable_uploads', return_value=True)
    @patch('spellbookserver.get_uploads_dir', return_value='/tmp/uploads')
    @patch('spellbookserver.os.path.exists', return_value=True)
    @patch('spellbookserver.request')
    @patch('spellbookserver.get_allowed_extensions', return_value='jpg,jpeg,png')
    @patch('spellbookserver.get_max_file_size', return_value=100)
    @patch('spellbookserver.magic.Magic')
    @patch('spellbookserver.LOG')
    def test_upload_file_too_large(self, mock_log, mock_magic_cls, mock_max, mock_ext, mock_req, mock_exists, mock_dir, mock_enable, mock_resp):
        mock_file = MagicMock()
        mock_file.filename = 'test.jpg'
        mock_file.file.read.return_value = b'x' * 200
        mock_req.files.get.return_value = mock_file
        mock_mime = MagicMock()
        mock_mime.from_buffer.return_value = 'image/jpeg'
        mock_magic_cls.return_value = mock_mime
        result = SpellbookRESTAPI.upload_file()
        assert 'error' in result
        assert mock_resp.status == 413

    @patch('spellbookserver.response')
    @patch('spellbookserver.get_enable_uploads', return_value=True)
    @patch('spellbookserver.get_uploads_dir', return_value='/tmp/uploads')
    @patch('spellbookserver.os.path.exists', return_value=True)
    @patch('spellbookserver.request')
    @patch('spellbookserver.get_allowed_extensions', return_value='jpg,jpeg,png')
    @patch('spellbookserver.get_max_file_size', return_value=100)
    @patch('spellbookserver.LOG')
    def test_upload_declared_content_length_too_large(self, mock_log, mock_max, mock_ext, mock_req, mock_exists, mock_dir, mock_enable, mock_resp):
        mock_file = MagicMock()
        mock_file.filename = 'test.jpg'
        mock_req.files.get.return_value = mock_file
        mock_req.content_length = 200
        result = SpellbookRESTAPI.upload_file()
        assert 'error' in result
        assert mock_resp.status == 413
        mock_file.file.read.assert_not_called()
        mock_req.files.get.assert_not_called()

    @patch('spellbookserver.response')
    @patch('spellbookserver.get_enable_uploads', return_value=True)
    @patch('spellbookserver.get_uploads_dir', return_value='/tmp/uploads')
    @patch('spellbookserver.os.path.exists', return_value=True)
    @patch('spellbookserver.request')
    @patch('spellbookserver.get_allowed_extensions', return_value='jpg,jpeg,png')
    @patch('spellbookserver.get_max_file_size', return_value=100)
    @patch('spellbookserver.LOG')
    def test_upload_declared_content_length_absent(self, mock_log, mock_max, mock_ext, mock_req, mock_exists, mock_dir, mock_enable, mock_resp):
        mock_file = MagicMock()
        mock_file.filename = 'test.exe'
        mock_req.files.get.return_value = mock_file
        mock_req.content_length = None
        result = SpellbookRESTAPI.upload_file()
        assert mock_resp.status == 403
        assert 'File extension' in result['error']
        mock_req.files.get.assert_called_once()

    @patch('spellbookserver.response')
    @patch('spellbookserver.get_enable_uploads', return_value=True)
    @patch('spellbookserver.get_uploads_dir', return_value='/tmp/uploads')
    @patch('spellbookserver.os.path.exists', return_value=True)
    @patch('spellbookserver.request')
    @patch('spellbookserver.get_allowed_extensions', return_value='jpg,jpeg,png')
    @patch('spellbookserver.get_max_file_size', return_value=100)
    @patch('spellbookserver.LOG')
    def test_upload_declared_content_length_negative_one(self, mock_log, mock_max, mock_ext, mock_req, mock_exists, mock_dir, mock_enable, mock_resp):
        mock_file = MagicMock()
        mock_file.filename = 'test.exe'
        mock_req.files.get.return_value = mock_file
        mock_req.content_length = -1
        result = SpellbookRESTAPI.upload_file()
        assert mock_resp.status == 403
        assert 'File extension' in result['error']
        mock_req.files.get.assert_called_once()

    @patch('spellbookserver.response')
    @patch('spellbookserver.get_enable_uploads', return_value=True)
    @patch('spellbookserver.get_uploads_dir', return_value='/tmp/uploads')
    @patch('spellbookserver.os.path.exists', return_value=True)
    @patch('spellbookserver.request')
    @patch('spellbookserver.get_allowed_extensions', return_value='jpg,jpeg,png')
    @patch('spellbookserver.get_max_file_size', return_value=100)
    @patch('spellbookserver.LOG')
    def test_upload_declared_content_length_exact_boundary(self, mock_log, mock_max, mock_ext, mock_req, mock_exists, mock_dir, mock_enable, mock_resp):
        mock_file = MagicMock()
        mock_file.filename = 'test.exe'
        mock_req.files.get.return_value = mock_file
        mock_req.content_length = 100
        result = SpellbookRESTAPI.upload_file()
        assert mock_resp.status == 403
        assert 'File extension' in result['error']
        mock_req.files.get.assert_called_once()

    @patch('spellbookserver.response')
    @patch('spellbookserver.get_enable_uploads', return_value=True)
    @patch('spellbookserver.get_uploads_dir', return_value='/tmp/uploads')
    @patch('spellbookserver.os.path.exists', return_value=True)
    @patch('spellbookserver.request')
    @patch('spellbookserver.get_allowed_extensions', return_value='jpg,jpeg,png')
    @patch('spellbookserver.get_max_file_size', return_value=100)
    @patch('spellbookserver.magic.Magic')
    @patch('spellbookserver.LOG')
    def test_upload_read_bounded_to_max_file_size_plus_one(self, mock_log, mock_magic_cls, mock_max, mock_ext, mock_req, mock_exists, mock_dir, mock_enable, mock_resp):
        mock_file = MagicMock()
        mock_file.filename = 'test.jpg'
        sizes = []

        def read_side_effect(size):
            sizes.append(size)
            return b'x' * min(size, 10)

        mock_file.file.read.side_effect = read_side_effect
        mock_req.files.get.return_value = mock_file
        mock_req.content_length = 50
        mock_mime = MagicMock()
        mock_mime.from_buffer.return_value = 'application/exe'
        mock_magic_cls.return_value = mock_mime
        SpellbookRESTAPI.upload_file()
        mock_file.file.read.assert_called_once_with(101)
        assert sizes == [101]
        assert mock_resp.status == 403

    @patch('spellbookserver.response')
    @patch('spellbookserver.get_enable_uploads', return_value=True)
    @patch('spellbookserver.get_uploads_dir', return_value='/tmp/uploads')
    @patch('spellbookserver.os.path.exists', return_value=True)
    @patch('spellbookserver.request')
    @patch('spellbookserver.get_allowed_extensions', return_value='jpg,jpeg,png')
    @patch('spellbookserver.get_max_file_size', return_value=1000000)
    @patch('spellbookserver.magic.Magic')
    @patch('spellbookserver.uuid')
    @patch('spellbookserver.LOG')
    def test_upload_success(self, mock_log, mock_uuid, mock_magic_cls, mock_max, mock_ext, mock_req, mock_exists, mock_dir, mock_enable, mock_resp):
        mock_uuid.uuid4.return_value = 'test-uuid'
        mock_file = MagicMock()
        mock_file.filename = 'test.jpg'
        mock_file.file.read.return_value = b'valid_image_data'
        mock_req.files.get.return_value = mock_file
        mock_mime = MagicMock()
        mock_mime.from_buffer.return_value = 'image/jpeg'
        mock_magic_cls.return_value = mock_mime
        result = SpellbookRESTAPI.upload_file()
        assert result['file_id'] == 'test-uuid.jpg'
        assert result['file_name'] == 'test.jpg'
        mock_file.save.assert_called_once()

    @patch('spellbookserver.response')
    @patch('spellbookserver.get_enable_uploads', return_value=True)
    @patch('spellbookserver.get_uploads_dir', return_value='/tmp/uploads')
    @patch('spellbookserver.os.path.exists', return_value=True)
    @patch('spellbookserver.request')
    @patch('spellbookserver.get_allowed_extensions', return_value='jpg,jpeg,png')
    @patch('spellbookserver.get_max_file_size', return_value=1000000)
    @patch('spellbookserver.magic.Magic')
    @patch('spellbookserver.uuid')
    @patch('spellbookserver.LOG')
    def test_upload_save_exception(self, mock_log, mock_uuid, mock_magic_cls, mock_max, mock_ext, mock_req, mock_exists, mock_dir, mock_enable, mock_resp):
        mock_uuid.uuid4.return_value = 'test-uuid'
        mock_file = MagicMock()
        mock_file.filename = 'test.jpg'
        mock_file.file.read.return_value = b'valid_image_data'
        mock_file.save.side_effect = OSError('disk full')
        mock_req.files.get.return_value = mock_file
        mock_mime = MagicMock()
        mock_mime.from_buffer.return_value = 'image/jpeg'
        mock_magic_cls.return_value = mock_mime
        result = SpellbookRESTAPI.upload_file()
        assert 'error' in result
        assert mock_resp.status == 500


class TestTranscribe:
    @patch('spellbookserver.request')
    @patch('spellbookserver.get_enable_transcribe', return_value=False)
    def test_transcribe_disabled(self, mock_enable, mock_req):
        mock_req.method = 'POST'
        result = SpellbookRESTAPI.transcribe()
        assert '403' in str(result.status)

    @patch('spellbookserver.request')
    @patch('spellbookserver.get_enable_transcribe', return_value=True)
    def test_transcribe_no_file(self, mock_enable, mock_req):
        mock_req.method = 'POST'
        mock_req.files.get.return_value = None
        result = SpellbookRESTAPI.transcribe()
        assert '400' in str(result.status)

    @patch('spellbookserver.request')
    @patch('spellbookserver.get_enable_transcribe', return_value=True)
    @patch('spellbookserver.get_allowed_extensions_transcribe', return_value='mp3')
    def test_transcribe_bad_extension(self, mock_ext, mock_enable, mock_req):
        mock_req.method = 'POST'
        mock_file = MagicMock()
        mock_file.filename = 'test.exe'
        mock_req.files.get.return_value = mock_file
        result = SpellbookRESTAPI.transcribe()
        assert '403' in str(result.status)

    @patch('spellbookserver.request')
    @patch('spellbookserver.get_enable_transcribe', return_value=True)
    @patch('spellbookserver.get_allowed_extensions_transcribe', return_value='mp3')
    @patch('spellbookserver.magic.Magic')
    @patch('spellbookserver.LOG')
    def test_transcribe_bad_mime_type(self, mock_log, mock_magic_cls, mock_ext, mock_enable, mock_req):
        mock_req.method = 'POST'
        mock_file = MagicMock()
        mock_file.filename = 'test.mp3'
        mock_file.file.read.return_value = b'fake_data'
        mock_req.files.get.return_value = mock_file
        mock_mime = MagicMock()
        mock_mime.from_buffer.return_value = 'text/plain'
        mock_magic_cls.return_value = mock_mime
        result = SpellbookRESTAPI.transcribe()
        assert '403' in str(result.status)

    @patch('spellbookserver.request')
    @patch('spellbookserver.get_enable_transcribe', return_value=True)
    @patch('spellbookserver.get_allowed_extensions_transcribe', return_value='mp3')
    @patch('spellbookserver.get_max_file_size_transcribe', return_value=100)
    @patch('spellbookserver.magic.Magic')
    @patch('spellbookserver.LOG')
    def test_transcribe_file_too_large(self, mock_log, mock_magic_cls, mock_max, mock_ext, mock_enable, mock_req):
        mock_req.method = 'POST'
        mock_file = MagicMock()
        mock_file.filename = 'test.mp3'
        mock_file.file.read.return_value = b'x' * 200
        mock_req.files.get.return_value = mock_file
        mock_mime = MagicMock()
        mock_mime.from_buffer.return_value = 'audio/mpeg'
        mock_magic_cls.return_value = mock_mime
        result = SpellbookRESTAPI.transcribe()
        assert '413' in str(result.status)

    @patch('spellbookserver.request')
    @patch('spellbookserver.get_enable_transcribe', return_value=True)
    @patch('spellbookserver.get_allowed_extensions_transcribe', return_value='mp3')
    @patch('spellbookserver.get_max_file_size_transcribe', return_value=100)
    @patch('spellbookserver.LOG')
    def test_transcribe_declared_content_length_too_large(self, mock_log, mock_max, mock_ext, mock_enable, mock_req):
        mock_req.method = 'POST'
        mock_file = MagicMock()
        mock_file.filename = 'test.mp3'
        mock_req.files.get.return_value = mock_file
        mock_req.content_length = 200
        result = SpellbookRESTAPI.transcribe()
        assert '413' in str(result.status)
        mock_file.file.read.assert_not_called()
        mock_req.files.get.assert_not_called()

    @patch('spellbookserver.request')
    @patch('spellbookserver.get_enable_transcribe', return_value=True)
    @patch('spellbookserver.get_allowed_extensions_transcribe', return_value='mp3')
    @patch('spellbookserver.get_max_file_size_transcribe', return_value=100)
    @patch('spellbookserver.LOG')
    def test_transcribe_declared_content_length_absent(self, mock_log, mock_max, mock_ext, mock_enable, mock_req):
        mock_req.method = 'POST'
        mock_file = MagicMock()
        mock_file.filename = 'test.exe'
        mock_req.files.get.return_value = mock_file
        mock_req.content_length = None
        result = SpellbookRESTAPI.transcribe()
        assert '403' in str(result.status)
        assert 'File extension' in result.body['error']
        mock_req.files.get.assert_called_once()

    @patch('spellbookserver.request')
    @patch('spellbookserver.get_enable_transcribe', return_value=True)
    @patch('spellbookserver.get_allowed_extensions_transcribe', return_value='mp3')
    @patch('spellbookserver.get_max_file_size_transcribe', return_value=100)
    @patch('spellbookserver.LOG')
    def test_transcribe_declared_content_length_negative_one(self, mock_log, mock_max, mock_ext, mock_enable, mock_req):
        mock_req.method = 'POST'
        mock_file = MagicMock()
        mock_file.filename = 'test.exe'
        mock_req.files.get.return_value = mock_file
        mock_req.content_length = -1
        result = SpellbookRESTAPI.transcribe()
        assert '403' in str(result.status)
        assert 'File extension' in result.body['error']
        mock_req.files.get.assert_called_once()

    @patch('spellbookserver.request')
    @patch('spellbookserver.get_enable_transcribe', return_value=True)
    @patch('spellbookserver.get_allowed_extensions_transcribe', return_value='mp3')
    @patch('spellbookserver.get_max_file_size_transcribe', return_value=100)
    @patch('spellbookserver.LOG')
    def test_transcribe_declared_content_length_exact_boundary(self, mock_log, mock_max, mock_ext, mock_enable, mock_req):
        mock_req.method = 'POST'
        mock_file = MagicMock()
        mock_file.filename = 'test.exe'
        mock_req.files.get.return_value = mock_file
        mock_req.content_length = 100
        result = SpellbookRESTAPI.transcribe()
        assert '403' in str(result.status)
        assert 'File extension' in result.body['error']
        mock_req.files.get.assert_called_once()

    @patch('spellbookserver.request')
    @patch('spellbookserver.get_enable_transcribe', return_value=True)
    @patch('spellbookserver.get_allowed_extensions_transcribe', return_value='mp3')
    @patch('spellbookserver.get_max_file_size_transcribe', return_value=100)
    @patch('spellbookserver.magic.Magic')
    @patch('spellbookserver.LOG')
    def test_transcribe_read_bounded_to_max_file_size_plus_one(self, mock_log, mock_magic_cls, mock_max, mock_ext, mock_enable, mock_req):
        mock_req.method = 'POST'
        mock_file = MagicMock()
        mock_file.filename = 'test.mp3'
        sizes = []

        def read_side_effect(size):
            sizes.append(size)
            return b'x' * min(size, 10)

        mock_file.file.read.side_effect = read_side_effect
        mock_req.files.get.return_value = mock_file
        mock_req.content_length = 50
        mock_mime = MagicMock()
        mock_mime.from_buffer.return_value = 'text/plain'
        mock_magic_cls.return_value = mock_mime
        result = SpellbookRESTAPI.transcribe()
        mock_file.file.read.assert_called_once_with(101)
        assert sizes == [101]
        assert '403' in str(result.status)

    @patch('spellbookserver.request')
    @patch('spellbookserver.time.time', side_effect=[1000.0, 1001.0])
    @patch('spellbookserver.get_enable_transcribe', return_value=True)
    @patch('spellbookserver.get_allowed_extensions_transcribe', return_value='mp3')
    @patch('spellbookserver.get_max_file_size_transcribe', return_value=1000000)
    @patch('spellbookserver.magic.Magic')
    @patch('spellbookserver.LOG')
    def test_transcribe_success(self, mock_log, mock_magic_cls, mock_max, mock_ext, mock_enable, mock_time, mock_req):
        mock_req.method = 'POST'
        mock_file = MagicMock()
        mock_file.filename = 'test.mp3'
        mock_file.file.read.return_value = b'audio_data'
        mock_req.files.get.return_value = mock_file
        mock_mime = MagicMock()
        mock_mime.from_buffer.return_value = 'audio/mpeg'
        mock_magic_cls.return_value = mock_mime

        mock_segment1 = MagicMock()
        mock_segment1.start = 0.0
        mock_segment1.end = 1.0
        mock_segment1.text = 'Hello world'

        with patch('spellbookserver.WHISPER_MODEL', create=True) as mock_whisper:
            mock_whisper.transcribe.return_value = ([mock_segment1], MagicMock())
            result = SpellbookRESTAPI.transcribe()
            assert result['full_text'] == 'Hello world'
            assert result['calculation_time'] == 1.0
            assert len(result['segments']) == 1

    @patch('spellbookserver.request')
    @patch('spellbookserver.get_enable_transcribe', return_value=True)
    @patch('spellbookserver.get_allowed_extensions_transcribe', return_value='mp3,mp4')
    @patch('spellbookserver.get_max_file_size_transcribe', return_value=1000000)
    @patch('spellbookserver.magic.Magic')
    @patch('spellbookserver.convert_aac_to_opus')
    @patch('spellbookserver.LOG')
    @patch('spellbookserver.get_cors_allowed_origins', return_value=[])
    def test_transcribe_mp4_conversion(self, mock_cors, mock_log, mock_convert, mock_magic_cls, mock_max, mock_ext, mock_enable, mock_req):
        mock_req.method = 'POST'
        mock_file = MagicMock()
        mock_file.filename = 'test.mp4'
        mock_file.file.read.return_value = b'video_data'
        mock_req.files.get.return_value = mock_file
        mock_mime = MagicMock()
        mock_mime.from_buffer.return_value = 'video/mp4'
        mock_magic_cls.return_value = mock_mime

        def fake_convert(input_file, opus_file):
            with open(opus_file, 'wb') as f:
                f.write(b'opus_data')

        mock_convert.side_effect = fake_convert

        mock_segment1 = MagicMock()
        mock_segment1.start = 0.0
        mock_segment1.end = 2.0
        mock_segment1.text = 'Converted audio'

        with patch('spellbookserver.WHISPER_MODEL', create=True) as mock_whisper:
            mock_whisper.transcribe.return_value = ([mock_segment1], MagicMock())
            result = SpellbookRESTAPI.transcribe()
            mock_convert.assert_called_once()
            assert result['full_text'] == 'Converted audio'

    @patch('spellbookserver.request')
    @patch('spellbookserver.get_enable_transcribe', return_value=True)
    @patch('spellbookserver.get_allowed_extensions_transcribe', return_value='mp3,mp4')
    @patch('spellbookserver.get_max_file_size_transcribe', return_value=1000000)
    @patch('spellbookserver.magic.Magic')
    @patch('spellbookserver.convert_aac_to_opus')
    @patch('spellbookserver.LOG')
    @patch('spellbookserver.get_cors_allowed_origins', return_value=[])
    def test_transcribe_mp4_no_cwd_files(self, mock_cors, mock_log, mock_convert, mock_magic_cls, mock_max, mock_ext, mock_enable, mock_req):
        """MP4 conversion uses per-request temp files, not shared CWD filenames."""
        mock_req.method = 'POST'
        mock_file = MagicMock()
        mock_file.filename = 'test.mp4'
        mock_file.file.read.return_value = b'video_data'
        mock_req.files.get.return_value = mock_file
        mock_mime = MagicMock()
        mock_mime.from_buffer.return_value = 'video/mp4'
        mock_magic_cls.return_value = mock_mime

        convert_inputs = []

        def fake_convert(input_file, opus_file):
            convert_inputs.append(input_file)
            with open(opus_file, 'wb') as f:
                f.write(b'opus_data')

        mock_convert.side_effect = fake_convert

        mock_segment1 = MagicMock()
        mock_segment1.start = 0.0
        mock_segment1.end = 2.0
        mock_segment1.text = 'Converted audio'

        with patch('spellbookserver.WHISPER_MODEL', create=True) as mock_whisper:
            mock_whisper.transcribe.return_value = ([mock_segment1], MagicMock())
            result = SpellbookRESTAPI.transcribe()

        mock_convert.assert_called_once()
        assert result['full_text'] == 'Converted audio'
        assert convert_inputs and all('tmp_audio.mp3' not in p for p in convert_inputs)
        assert not os.path.exists('tmp_audio.mp3')
        assert not os.path.exists('opus_audio.opus')

    def test_transcode_mp4_to_opus_returns_bytesio(self):
        def fake_convert(input_file, opus_file):
            with open(opus_file, 'wb') as f:
                f.write(b'opus_data')

        with patch('spellbookserver.convert_aac_to_opus', side_effect=fake_convert) as mock_convert:
            result = _transcode_mp4_to_opus(b'mp4bytes')

        assert isinstance(result, io.BytesIO)
        assert result.read() == b'opus_data'
        mock_convert.assert_called_once()

    def test_transcode_mp4_to_opus_cleans_up_on_error(self):
        with patch('spellbookserver.convert_aac_to_opus', side_effect=ValueError('boom')), \
             pytest.raises(ValueError):
            _transcode_mp4_to_opus(b'x')

    def test_transcode_mp4_to_opus_isolated_per_request(self):
        convert_inputs = []

        def fake_convert(input_file, opus_file):
            convert_inputs.append(input_file)
            with open(opus_file, 'wb') as f:
                f.write(b'opus_data')

        with patch('spellbookserver.convert_aac_to_opus', side_effect=fake_convert):
            first = _transcode_mp4_to_opus(b'one')
            second = _transcode_mp4_to_opus(b'two')

        assert first.read() == b'opus_data'
        assert second.read() == b'opus_data'
        assert len(convert_inputs) == 2
        assert convert_inputs[0] != convert_inputs[1]


class TestWhisperModelLoading:

    def test_whisper_model_loaded_when_transcribe_enabled(self):
        """Cover the module-level WhisperModel loading block (spellbookserver.py:50-56)."""
        path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'spellbookserver.py')
        spec = importlib.util.spec_from_file_location('spellbookserver_transcribe_enabled', path)
        mod = importlib.util.module_from_spec(spec)
        with patch('helpers.configurationhelpers.get_enable_transcribe', return_value=True), \
             patch('helpers.configurationhelpers.get_model_size_transcribe', return_value='tiny'), \
             patch('faster_whisper.WhisperModel') as mock_whisper:
            spec.loader.exec_module(mod)
        mock_whisper.assert_called_once()


class TestConvertAacToOpus:
    @patch('spellbookserver.subprocess.run')
    @patch('builtins.open', mock_open(read_data=b'data'))
    def test_convert_aac_to_opus(self, mock_subprocess):
        mock_subprocess.return_value = MagicMock(returncode=0, stderr=b'')
        convert_aac_to_opus('input.mp3', 'output.opus')
        mock_subprocess.assert_called_once()
        args = mock_subprocess.call_args[0][0]
        assert isinstance(args, list)
        assert 'ffmpeg' in args
        assert 'input.mp3' in args
        assert 'output.opus' in args
        assert mock_subprocess.call_args.kwargs['shell'] is False

    @patch('spellbookserver.subprocess.run')
    def test_convert_aac_to_opus_failure(self, mock_subprocess):
        mock_subprocess.return_value = MagicMock(returncode=1, stderr=b'ffmpeg error')
        with pytest.raises(ValueError):
            convert_aac_to_opus('input.mp3', 'output.opus')


class TestInitializeRequestsLog:
    @patch('spellbookserver.RotatingFileHandler')
    @patch('spellbookserver.logging.getLogger')
    def test_initialize_requests_log(self, mock_get_logger, mock_handler):
        mock_logger = MagicMock()
        mock_get_logger.return_value = mock_logger
        result = SpellbookRESTAPI.initialize_requests_log('/tmp/logs')
        assert result is mock_logger
        mock_handler.assert_called_once()
        mock_logger.addHandler.assert_called_once()
        mock_logger.setLevel.assert_called_once_with(logging.DEBUG)


class TestSSLWebServer:
    @patch('spellbookserver.LOG')
    def test_ssl_web_server_run(self, mock_log):
        """Test SSLWebServer.run starts CherryPy server with SSL adapter."""
        from spellbookserver import SSLWebServer
        adapter = SSLWebServer(host='0.0.0.0', port=443)
        with patch('cheroot.wsgi.Server') as mock_server_cls, \
             patch('cheroot.ssl.builtin.BuiltinSSLAdapter') as mock_ssl_adapter, \
             patch('spellbookserver.get_ssl_certificate', return_value='cert.pem'), \
             patch('spellbookserver.get_ssl_private_key', return_value='key.pem'), \
             patch('spellbookserver.get_ssl_certificate_chain', return_value=''):
            mock_server = MagicMock()
            mock_server_cls.return_value = mock_server
            adapter.run('handler')
            mock_server_cls.assert_called_once_with(('0.0.0.0', 443), 'handler')
            mock_ssl_adapter.assert_called_once()
            mock_server.start.assert_called_once()

    @patch('spellbookserver.LOG')
    def test_ssl_web_server_run_exception(self, mock_log):
        """Test SSLWebServer.run handles start exception."""
        from spellbookserver import SSLWebServer
        adapter = SSLWebServer(host='0.0.0.0', port=443)
        with patch('cheroot.wsgi.Server') as mock_server_cls, \
             patch('cheroot.ssl.builtin.BuiltinSSLAdapter'), \
             patch('spellbookserver.get_ssl_certificate', return_value='cert.pem'), \
             patch('spellbookserver.get_ssl_private_key', return_value='key.pem'), \
             patch('spellbookserver.get_ssl_certificate_chain', return_value=''):
            mock_server = MagicMock()
            mock_server.start.side_effect = ValueError('bind failed')
            mock_server_cls.return_value = mock_server
            adapter.run('handler')
            mock_server.stop.assert_called_once()
            mock_log.error.assert_called_once()


class TestSpellbookInit:
    """Tests for SpellbookRESTAPI.__init__ to cover uncovered runtime paths."""

    @patch('spellbookserver.get_enable_ssl', return_value=False)
    @patch('spellbookserver.get_enable_wallet', return_value=False)
    @patch('spellbookserver.get_explorers', return_value={'blockstream': {}})
    @patch('spellbookserver.get_host', return_value='localhost')
    @patch('spellbookserver.get_port', return_value=8080)
    @patch('spellbookserver.os.path.isfile', return_value=True)
    @patch('bottle.Bottle.run')
    @patch('spellbookserver.LOG')
    def test_init_api_keys_not_present(self, mock_log, mock_run, mock_isfile, mock_port, mock_host, mock_explorers, mock_wallet, mock_ssl):
        """Test __init__ generates API keys when file doesn't exist (lines 113-114)."""
        mock_isfile.return_value = False
        with patch('spellbookserver.initialize_api_keys_file') as mock_init:
            SpellbookRESTAPI()
            mock_init.assert_called_once()

    @patch('spellbookserver.get_enable_ssl', return_value=False)
    @patch('spellbookserver.get_explorers', return_value={'blockstream': {}})
    @patch('spellbookserver.get_host', return_value='localhost')
    @patch('spellbookserver.get_port', return_value=8080)
    @patch('spellbookserver.os.path.isfile', return_value=True)
    @patch('bottle.Bottle.run')
    @patch('spellbookserver.LOG')
    @patch('spellbookserver.get_hot_wallet', side_effect=ValueError('decryption failed'))
    @patch('spellbookserver.get_enable_wallet', return_value=True)
    def test_init_wallet_decryption_failure(self, mock_wallet, mock_get_wallet, mock_log, mock_run, mock_isfile, mock_port, mock_host, mock_explorers, mock_ssl):
        """Test __init__ handles hot wallet decryption failure (lines 120-123)."""
        with pytest.raises(SystemExit) as exc_info:
            SpellbookRESTAPI()
        assert exc_info.value.code == 1

    @patch('spellbookserver.get_enable_ssl', return_value=False)
    @patch('spellbookserver.get_enable_wallet', return_value=False)
    @patch('spellbookserver.get_explorers', return_value={})
    @patch('spellbookserver.get_host', return_value='localhost')
    @patch('spellbookserver.get_port', return_value=8080)
    @patch('spellbookserver.os.path.isfile', return_value=True)
    @patch('bottle.Bottle.run')
    @patch('spellbookserver.LOG')
    def test_init_no_explorers(self, mock_log, mock_run, mock_isfile, mock_port, mock_host, mock_explorers, mock_wallet, mock_ssl):
        """Test __init__ warns when no explorers configured (line 231)."""
        SpellbookRESTAPI()
        mock_log.warning.assert_called_once_with('No block explorers configured!')

    @patch('spellbookserver.get_enable_ssl', return_value=True)
    @patch('spellbookserver.get_enable_wallet', return_value=False)
    @patch('spellbookserver.get_explorers', return_value={'blockstream': {}})
    @patch('spellbookserver.get_host', return_value='localhost')
    @patch('spellbookserver.get_port', return_value=8080)
    @patch('spellbookserver.os.path.isfile', return_value=True)
    @patch('bottle.Bottle.run')
    @patch('spellbookserver.LOG')
    def test_init_ssl_enabled(self, mock_log, mock_run, mock_isfile, mock_port, mock_host, mock_explorers, mock_wallet, mock_ssl):
        """Test __init__ starts SSL server when enabled (line 236)."""
        SpellbookRESTAPI()
        mock_run.assert_called_once_with(host='localhost', port=8080, debug=False, server='sslwebserver')

    @patch('spellbookserver.get_enable_ssl', return_value=False)
    @patch('spellbookserver.get_enable_wallet', return_value=False)
    @patch('spellbookserver.get_explorers', return_value={'blockstream': {}})
    @patch('spellbookserver.get_host', return_value='localhost')
    @patch('spellbookserver.get_port', return_value=8080)
    @patch('spellbookserver.os.path.isfile', return_value=True)
    @patch('bottle.Bottle.run', side_effect=ValueError('server crashed'))
    @patch('spellbookserver.get_mail_on_exception', return_value=False)
    @patch('spellbookserver.LOG')
    def test_init_server_exception_no_mail(self, mock_log, mock_mail, mock_run, mock_isfile, mock_port, mock_host, mock_explorers, mock_wallet, mock_ssl):
        """Test __init__ handles server exception without sending mail (lines 240-244)."""
        SpellbookRESTAPI()
        mock_log.error.assert_any_call('An exception occurred in the main loop: server crashed')

    @patch('spellbookserver.get_enable_ssl', return_value=False)
    @patch('spellbookserver.get_enable_wallet', return_value=False)
    @patch('spellbookserver.get_explorers', return_value={'blockstream': {}})
    @patch('spellbookserver.get_host', return_value='localhost')
    @patch('spellbookserver.get_port', return_value=8080)
    @patch('spellbookserver.os.path.isfile', return_value=True)
    @patch('bottle.Bottle.run', side_effect=ValueError('server crashed'))
    @patch('spellbookserver.get_mail_on_exception', return_value=True)
    @patch('spellbookserver.get_notification_email', return_value='admin@test.com')
    @patch('spellbookserver.sendmail')
    @patch('spellbookserver.LOG')
    def test_init_server_exception_with_mail(self, mock_log, mock_sendmail, mock_email, mock_mail, mock_run, mock_isfile, mock_port, mock_host, mock_explorers, mock_wallet, mock_ssl):
        """Test __init__ handles server exception and sends mail (lines 240-253)."""
        SpellbookRESTAPI()
        mock_log.error.assert_any_call('An exception occurred in the main loop: server crashed')
        mock_sendmail.assert_called_once()


class TestAddressRouteRegex:
    """Regression test: bech32 addresses containing the digit '0' must route."""

    BECH32_ADDRESS = 'bc1qar0srrr7xfkvy5l643lydnw9re59gtzzwf5mdq'

    @patch('spellbookserver.get_enable_ssl', return_value=False)
    @patch('spellbookserver.get_enable_wallet', return_value=False)
    @patch('spellbookserver.get_explorers', return_value={'blockstream': {}})
    @patch('spellbookserver.get_host', return_value='localhost')
    @patch('spellbookserver.get_port', return_value=8080)
    @patch('spellbookserver.os.path.isfile', return_value=True)
    @patch('bottle.Bottle.run')
    @patch('spellbookserver.LOG')
    def test_bech32_address_with_zero_matches_all_address_routes(self, mock_log, mock_run, mock_isfile, mock_port, mock_host, mock_explorers, mock_wallet, mock_ssl):
        """Address routes must accept the digit '0' in the address segment."""
        app = SpellbookRESTAPI()

        # Document intent: the address charset includes the digit 0.
        assert re.fullmatch(r'[a-zA-Z0-9]+', self.BECH32_ADDRESS) is not None

        address_rules = [route.rule for route in app.routes if '/spellbook/addresses/' in route.rule]
        assert address_rules

        for rule in address_rules:
            path = re.sub(r'<address:re:[^>]+>', self.BECH32_ADDRESS, rule)
            _route, args = app.match({'REQUEST_METHOD': 'GET', 'PATH_INFO': path})
            assert args['address'] == self.BECH32_ADDRESS


class TestMainBlock:
    """Tests for the main() function in spellbookserver.py."""

    @patch('spellbookserver.get_enable_ssl', return_value=False)
    @patch('spellbookserver.get_enable_wallet', return_value=False)
    @patch('spellbookserver.get_enable_transcribe', return_value=False)
    @patch('spellbookserver.get_explorers', return_value={'blockstream': {}})
    @patch('spellbookserver.get_host', return_value='localhost')
    @patch('spellbookserver.get_port', return_value=8080)
    @patch('bottle.Bottle.run')
    @patch('spellbookserver.argparse.ArgumentParser')
    @patch('spellbookserver.ConfigParser')
    @patch('spellbookserver.what_is_my_ip', return_value='1.2.3.4')
    @patch('spellbookserver.os.path.isfile', return_value=True)
    @patch('builtins.open', mock_open())
    @patch('spellbookserver.LOG')
    def test_main_with_empty_host(self, mock_log, mock_isfile, mock_ip, mock_config_cls, mock_parser_cls, mock_run, mock_port, mock_host, mock_explorers, mock_transcribe, mock_wallet, mock_ssl):
        """Test main() when host is empty (sets IP from what_is_my_ip)."""
        mock_config = MagicMock()
        mock_config.get.return_value = ''
        mock_config_cls.return_value = mock_config

        original_argv = sys.argv
        try:
            sys.argv = ['spellbookserver.py']
            srv.main()
        except SystemExit:
            pass
        finally:
            sys.argv = original_argv

        mock_config.set.assert_called_once_with(section='RESTAPI', option='host', value='1.2.3.4')

    @patch('spellbookserver.get_enable_ssl', return_value=False)
    @patch('spellbookserver.get_enable_wallet', return_value=False)
    @patch('spellbookserver.get_enable_transcribe', return_value=False)
    @patch('spellbookserver.get_explorers', return_value={'blockstream': {}})
    @patch('spellbookserver.get_host', return_value='localhost')
    @patch('spellbookserver.get_port', return_value=8080)
    @patch('bottle.Bottle.run')
    @patch('spellbookserver.argparse.ArgumentParser')
    @patch('spellbookserver.ConfigParser')
    @patch('spellbookserver.what_is_my_ip', return_value='1.2.3.4')
    @patch('spellbookserver.os.path.isfile', return_value=True)
    @patch('builtins.open', mock_open())
    @patch('spellbookserver.LOG')
    def test_main_with_host_set(self, mock_log, mock_isfile, mock_ip, mock_config_cls, mock_parser_cls, mock_run, mock_port, mock_host, mock_explorers, mock_transcribe, mock_wallet, mock_ssl):
        """Test main() when host is already set (no update needed)."""
        mock_config = MagicMock()
        mock_config.get.return_value = '192.168.1.1'
        mock_config_cls.return_value = mock_config

        original_argv = sys.argv
        try:
            sys.argv = ['spellbookserver.py']
            srv.main()
        except SystemExit:
            pass
        finally:
            sys.argv = original_argv

        mock_config.set.assert_not_called()


class TestStateChangingRoutesArePost:
    """Regression tests: state-changing endpoints must NOT be reachable via GET.

    GET must be safe/idempotent.  These endpoints run actions (spawn processes,
    send mail, broadcast transactions) or activate/check triggers and reveal
    secrets, so they must only be registered for POST to prevent cross-site
    (CSRF) triggering via <img>/<link>/redirect.
    """

    STATE_CHANGING_RULES: ClassVar[list[str]] = [
        '/spellbook/triggers/<trigger_id:re:[a-zA-Z0-9_\\-.]+>/activate',
        '/spellbook/triggers/<trigger_id:re:[a-zA-Z0-9_\\-.]+>/check',
        '/spellbook/check_triggers',
        '/spellbook/actions/<action_id:re:[a-zA-Z0-9_\\-.]+>/run',
        '/spellbook/actions/<action_id:re:[a-zA-Z0-9_\\-.]+>/reveal',
    ]

    def _build_app(self):
        with patch('spellbookserver.get_enable_ssl', return_value=False), \
             patch('spellbookserver.get_enable_wallet', return_value=False), \
             patch('spellbookserver.get_explorers', return_value={'blockstream': {}}), \
             patch('spellbookserver.get_host', return_value='localhost'), \
             patch('spellbookserver.get_port', return_value=8080), \
             patch('spellbookserver.os.path.isfile', return_value=True), \
             patch('bottle.Bottle.run'), \
             patch('spellbookserver.LOG'):
            return SpellbookRESTAPI()

    def test_state_changing_rules_registered_as_post(self):
        app = self._build_app()
        registered = {}
        for route in app.routes:
            if route.rule in self.STATE_CHANGING_RULES:
                registered.setdefault(route.rule, set()).add(route.method)

        # Every state-changing rule must be registered and expose POST.
        for rule in self.STATE_CHANGING_RULES:
            assert rule in registered, f'{rule} is not registered'
            assert 'POST' in registered[rule], f'{rule} is not reachable via POST'

    def test_state_changing_rules_not_reachable_via_get(self):
        app = self._build_app()
        for route in app.routes:
            if route.rule in self.STATE_CHANGING_RULES:
                assert route.method != 'GET', f'{route.rule} must not be a GET route'


class TestCorsPreflightRoutes:
    """Regression tests: every CORS-opted route must answer OPTIONS preflight.

    The preflight handler is a lightweight 204 callback (cors_preflight), not
    the real GET/POST/DELETE handler, so browsers can complete preflight
    without triggering the actual endpoint.
    """

    CORS_RULES: ClassVar[list[str]] = [
        '/spellbook/upload',
        '/spellbook/transcribe',
        '/api/qr',
        '/files/<trigger_id:re:[a-zA-Z0-9_\\-.]+>',
        '/spellbook/triggers/<trigger_id:re:[a-zA-Z0-9_\\-.]+>/message',
        '/spellbook/triggers/<trigger_id:re:[a-zA-Z0-9_\\-.]+>/get',
        '/spellbook/triggers/<trigger_id:re:[a-zA-Z0-9_\\-.]+>/post',
        '/spellbook/triggers/<trigger_id:re:[a-zA-Z0-9_\\-.]+>/delete',
    ]

    def _build_app(self):
        with patch('spellbookserver.get_enable_ssl', return_value=False), \
             patch('spellbookserver.get_enable_wallet', return_value=False), \
             patch('spellbookserver.get_explorers', return_value={'blockstream': {}}), \
             patch('spellbookserver.get_host', return_value='localhost'), \
             patch('spellbookserver.get_port', return_value=8080), \
             patch('spellbookserver.os.path.isfile', return_value=True), \
             patch('bottle.Bottle.run'), \
             patch('spellbookserver.LOG'):
            return SpellbookRESTAPI()

    def test_cors_rules_have_options_preflight(self):
        app = self._build_app()
        options_callbacks = {}
        for route in app.routes:
            if route.method == 'OPTIONS':
                options_callbacks.setdefault(route.rule, set()).add(route.callback.__name__)

        for rule in self.CORS_RULES:
            assert rule in options_callbacks, f'{rule} has no OPTIONS route'
            assert 'cors_preflight' in options_callbacks[rule], f'{rule} OPTIONS is not cors_preflight'

    def test_upload_and_transcribe_options_are_preflight(self):
        app = self._build_app()
        callbacks = {}
        for route in app.routes:
            if route.method == 'OPTIONS':
                callbacks[route.rule] = route.callback.__name__

        assert callbacks['/spellbook/upload'] == 'cors_preflight'
        assert callbacks['/spellbook/transcribe'] == 'cors_preflight'


class TestGetRevealNoStore:
    """The reveal endpoint returns a decrypted secret and must not be cached."""

    @patch('spellbookserver.get_reveal')
    def test_get_reveal_sets_no_store_cache_control(self, mock_reveal):
        response.headers.pop('Cache-Control', None)
        try:
            with patch('decorators.check_authentication') as mock_dec:
                mock_dec.return_value = AuthenticationStatus.OK
                mock_reveal.return_value = {'secret': 's3cr3t'}
                result = SpellbookRESTAPI.get_reveal('act1')
            assert result == {'secret': 's3cr3t'}
            assert response.headers.get('Cache-Control') == 'no-store'
        finally:
            response.headers.pop('Cache-Control', None)
