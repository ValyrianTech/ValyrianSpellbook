#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Tests for the Voucher RedeemVoucher app module.

Covers the TOCTOU double-spend / non-atomic-write fix: the voucher is atomically
removed from ``active_vouchers.txt`` *before* the redeem transaction is sent, so a
concurrent request cannot claim the same voucher twice.

The app module lives at ``apps/Voucher/RedeemVoucher.py`` and is not importable as a
package (``apps.Voucher...``). It is therefore loaded by file path with
``importlib.util.spec_from_file_location``.
"""

import importlib.util
import os
from unittest import mock

import pytest

_APP_MODULE_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    'apps',
    'Voucher',
    'RedeemVoucher.py',
)

VALID_MAINNET_ADDRESS = '1BoatSLRHtKNngkdXEeobR76b53LETtpyT'


@pytest.fixture
def module(tmp_path_factory):
    """Load RedeemVoucher.py by path with get_app_data_dir pointed into a temp dir."""
    app_data_dir = tmp_path_factory.mktemp('voucher_appdata')
    spec = importlib.util.spec_from_file_location('redeem_voucher_module', _APP_MODULE_PATH)
    mod = importlib.util.module_from_spec(spec)
    with mock.patch('helpers.configurationhelpers.get_app_data_dir', return_value=str(app_data_dir)):
        spec.loader.exec_module(mod)
    return mod


def test_atomic_write_lines_success(module, tmp_path):
    path = tmp_path / 'vouchers.txt'
    module._atomic_write_lines(str(path), ['a', 'b'])

    assert path.read_text() == 'a\nb\n'
    assert os.listdir(tmp_path) == ['vouchers.txt']


def test_atomic_write_lines_empty(module, tmp_path):
    path = tmp_path / 'empty.txt'
    module._atomic_write_lines(str(path), [])

    assert path.read_text() == ''


def test_atomic_write_lines_replaces_existing(module, tmp_path):
    path = tmp_path / 'existing.txt'
    path.write_text('x\ny\n')

    module._atomic_write_lines(str(path), ['z'])

    assert path.read_text() == 'z\n'


def test_atomic_write_lines_cleans_up_on_error(module, tmp_path):
    path = tmp_path / 'target.txt'

    with mock.patch('os.replace', side_effect=OSError('boom')):
        with pytest.raises(OSError):
            module._atomic_write_lines(str(path), ['a'])

    assert os.listdir(tmp_path) == []


def test_lock_unlock_noop_when_fcntl_missing(module, tmp_path):
    path = tmp_path / 'lock.txt'
    path.write_text('')

    with mock.patch.object(module, 'fcntl', None):
        with open(path, 'r+') as fh:
            module._lock(fh)
            module._unlock(fh)


def test_claim_removes_voucher_before_send(module, tmp_path, monkeypatch):
    monkeypatch.setattr(module, 'VOUCHER_DIR', str(tmp_path))
    active_file = tmp_path / 'active_vouchers.txt'
    active_file.write_text('v1\nv2\n')

    monkeypatch.setattr(module, 'get_btc_price', lambda currency: 100000.0)

    rv = module.RedeemVoucher(json={'voucher': 'v1', 'address': VALID_MAINNET_ADDRESS})

    send_content = {}

    def fake_send(address, amount):
        send_content['content'] = active_file.read_text()
        return 'txid123'

    monkeypatch.setattr(rv, 'send_redeem_transaction', fake_send)
    notify = mock.Mock()
    monkeypatch.setattr(rv, 'send_notification_email', notify)

    rv.run()

    assert 'v1' not in send_content['content']
    assert send_content['content'] == 'v2\n'
    assert active_file.read_text() == 'v2\n'
    assert rv.http_response['txid'] == 'txid123'
    notify.assert_called_once()


def test_invalid_voucher_does_not_send(module, tmp_path, monkeypatch):
    monkeypatch.setattr(module, 'VOUCHER_DIR', str(tmp_path))
    active_file = tmp_path / 'active_vouchers.txt'
    active_file.write_text('v2\n')

    monkeypatch.setattr(module, 'get_btc_price', lambda currency: 100000.0)

    rv = module.RedeemVoucher(json={'voucher': 'nope', 'address': VALID_MAINNET_ADDRESS})
    send = mock.Mock()
    monkeypatch.setattr(rv, 'send_redeem_transaction', send)

    rv.run()

    send.assert_not_called()
    assert rv.http_response == {'error': 'Invalid voucher received: nope'}
    assert active_file.read_text() == 'v2\n'


def test_failed_send_sends_alert(module, tmp_path, monkeypatch):
    monkeypatch.setattr(module, 'VOUCHER_DIR', str(tmp_path))
    active_file = tmp_path / 'active_vouchers.txt'
    active_file.write_text('v1\n')

    monkeypatch.setattr(module, 'get_btc_price', lambda currency: 100000.0)

    rv = module.RedeemVoucher(json={'voucher': 'v1', 'address': VALID_MAINNET_ADDRESS})
    monkeypatch.setattr(rv, 'send_redeem_transaction', lambda address, amount: None)
    alert = mock.Mock()
    monkeypatch.setattr(rv, 'send_alert_email', alert)

    rv.run()

    alert.assert_called_once()
    assert rv.http_response == {'error': 'Unable to send redeem transaction'}


def test_missing_voucher_file_created(module, tmp_path, monkeypatch):
    monkeypatch.setattr(module, 'VOUCHER_DIR', str(tmp_path))
    active_file = tmp_path / 'active_vouchers.txt'

    monkeypatch.setattr(module, 'get_btc_price', lambda currency: 100000.0)

    rv = module.RedeemVoucher(json={'voucher': 'v1', 'address': VALID_MAINNET_ADDRESS})
    send = mock.Mock()
    monkeypatch.setattr(rv, 'send_redeem_transaction', send)

    rv.run()

    assert active_file.exists()
    assert active_file.read_text() == ''
    send.assert_not_called()
    assert rv.http_response == {'error': 'Invalid voucher received: v1'}
