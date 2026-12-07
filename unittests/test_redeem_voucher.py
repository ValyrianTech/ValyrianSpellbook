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
import stat
import threading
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


def test_atomic_write_lines_preserves_existing_mode(module, tmp_path):
    path = tmp_path / 'existing.txt'
    path.write_text('x\ny\n')
    os.chmod(path, 0o640)

    module._atomic_write_lines(str(path), ['a'])

    assert stat.S_IMODE(os.stat(path).st_mode) == 0o640


def test_atomic_write_lines_new_file_uses_umask_derived_mode(module, tmp_path):
    mask = os.umask(0)
    os.umask(mask)

    path = tmp_path / 'new.txt'
    module._atomic_write_lines(str(path), ['a'])

    assert stat.S_IMODE(os.stat(path).st_mode) == 0o666 & ~mask


def test_atomic_write_lines_cleans_up_on_error(module, tmp_path):
    path = tmp_path / 'target.txt'

    with mock.patch('os.replace', side_effect=OSError('boom')):
        with pytest.raises(OSError):
            module._atomic_write_lines(str(path), ['a'])

    assert os.listdir(tmp_path) == []


def test_atomic_write_lines_closes_tmp_on_error(module, tmp_path):
    path = tmp_path / 'target.txt'
    recorded = []

    real_named_temporary_file = __import__('tempfile').NamedTemporaryFile

    def recording_named_temporary_file(*args, **kwargs):
        tmp = real_named_temporary_file(*args, **kwargs)
        recorded.append(tmp)
        return tmp

    with mock.patch('tempfile.NamedTemporaryFile', side_effect=recording_named_temporary_file):
        with mock.patch('os.fsync', side_effect=OSError('fsync boom')):
            with pytest.raises(OSError):
                module._atomic_write_lines(str(path), ['a'])

    assert len(recorded) == 1
    assert recorded[0].closed is True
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
    assert active_file.read_text() == 'v1\n'
    assert active_file.read_text().splitlines() == ['v1']


def test_failed_send_restore_is_idempotent(module, tmp_path, monkeypatch):
    monkeypatch.setattr(module, 'VOUCHER_DIR', str(tmp_path))
    active_file = tmp_path / 'active_vouchers.txt'
    active_file.write_text('v1\n')

    monkeypatch.setattr(module, 'get_btc_price', lambda currency: 100000.0)

    rv = module.RedeemVoucher(json={'voucher': 'v1', 'address': VALID_MAINNET_ADDRESS})

    def fake_send(address, amount):
        # Simulate an operator re-adding the voucher while the send fails
        active_file.write_text('v1\n')
        return None

    monkeypatch.setattr(rv, 'send_redeem_transaction', fake_send)
    monkeypatch.setattr(rv, 'send_alert_email', mock.Mock())

    rv.run()

    assert active_file.read_text() == 'v1\n'


def test_send_alert_email_includes_restored_variable(module, monkeypatch):
    action = mock.Mock()
    monkeypatch.setattr(module, 'get_action', lambda action_id, action_type: action)

    module.RedeemVoucher.send_alert_email(voucher='v1', address=VALID_MAINNET_ADDRESS, txid=None)

    assert action.mail_variables['VOUCHER'] == 'v1'
    assert action.mail_variables['ADDRESS'] == VALID_MAINNET_ADDRESS
    assert action.mail_variables['TXID'] is None
    assert action.mail_variables['RESTORED'] == 'YES'
    action.run.assert_called_once()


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


def test_lock_taken_on_dedicated_lock_file_and_data_reread_fresh(module, tmp_path, monkeypatch):
    monkeypatch.setattr(module, 'VOUCHER_DIR', str(tmp_path))
    active_file = tmp_path / 'active_vouchers.txt'
    active_file.write_text('v1\nv2\n')

    monkeypatch.setattr(module, 'get_btc_price', lambda currency: 100000.0)

    rv = module.RedeemVoucher(json={'voucher': 'v1', 'address': VALID_MAINNET_ADDRESS})
    send = mock.Mock()
    monkeypatch.setattr(rv, 'send_redeem_transaction', send)

    locked_names = []

    def fake_lock(lock_file):
        assert os.path.basename(lock_file.name) == 'active_vouchers.lock'
        locked_names.append(lock_file.name)
        # Simulate a concurrent redeemer that already replaced the data file
        # (new inode) after we acquired the lock on the dedicated lock file.
        active_file.write_text('v2\n')

    monkeypatch.setattr(module, '_lock', fake_lock)

    rv.run()

    assert locked_names == [str(tmp_path / 'active_vouchers.lock')]
    send.assert_not_called()
    assert rv.http_response == {'error': 'Invalid voucher received: v1'}
    assert active_file.read_text() == 'v2\n'


def test_lock_file_created_when_missing(module, tmp_path, monkeypatch):
    monkeypatch.setattr(module, 'VOUCHER_DIR', str(tmp_path))
    active_file = tmp_path / 'active_vouchers.txt'
    active_file.write_text('v1\n')

    monkeypatch.setattr(module, 'get_btc_price', lambda currency: 100000.0)

    rv = module.RedeemVoucher(json={'voucher': 'v1', 'address': VALID_MAINNET_ADDRESS})
    monkeypatch.setattr(rv, 'send_redeem_transaction', lambda address, amount: 'txid')
    monkeypatch.setattr(rv, 'send_notification_email', mock.Mock())

    lock_file = tmp_path / 'active_vouchers.lock'
    assert not lock_file.exists()

    rv.run()

    assert lock_file.exists()
    assert rv.http_response['txid'] == 'txid'


def test_run_with_fcntl_none_noop_lock(module, tmp_path, monkeypatch):
    monkeypatch.setattr(module, 'VOUCHER_DIR', str(tmp_path))
    active_file = tmp_path / 'active_vouchers.txt'
    active_file.write_text('v1\n')

    monkeypatch.setattr(module, 'get_btc_price', lambda currency: 100000.0)

    rv = module.RedeemVoucher(json={'voucher': 'v1', 'address': VALID_MAINNET_ADDRESS})
    monkeypatch.setattr(rv, 'send_redeem_transaction', lambda address, amount: 'txid')
    monkeypatch.setattr(rv, 'send_notification_email', mock.Mock())

    with mock.patch.object(module, 'fcntl', None):
        rv.run()

    assert rv.http_response['txid'] == 'txid'
    assert active_file.read_text() == ''


def test_concurrent_redemption_only_one_wins(module, tmp_path, monkeypatch):
    monkeypatch.setattr(module, 'VOUCHER_DIR', str(tmp_path))
    active_vouchers_file = tmp_path / 'active_vouchers.txt'
    active_vouchers_file.write_text('v1\n')

    monkeypatch.setattr(module, 'get_btc_price', lambda currency: 100000.0)

    rv1 = module.RedeemVoucher(json={'voucher': 'v1', 'address': VALID_MAINNET_ADDRESS})
    rv2 = module.RedeemVoucher(json={'voucher': 'v1', 'address': VALID_MAINNET_ADDRESS})

    monkeypatch.setattr(rv1, 'send_redeem_transaction', mock.Mock(return_value='txid'))
    monkeypatch.setattr(rv2, 'send_redeem_transaction', mock.Mock(return_value='txid'))
    monkeypatch.setattr(rv1, 'send_notification_email', mock.Mock())
    monkeypatch.setattr(rv2, 'send_notification_email', mock.Mock())

    barrier = threading.Barrier(2)
    results = {}

    def redeem(rv, name):
        barrier.wait()
        rv.run()
        results[name] = rv.http_response

    threads = [
        threading.Thread(target=redeem, args=(rv1, 'rv1')),
        threading.Thread(target=redeem, args=(rv2, 'rv2')),
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    responses = [results['rv1'], results['rv2']]

    assert sum(1 for response in responses if 'txid' in response) == 1
    assert sum(1 for response in responses if response == {'error': 'Invalid voucher received: v1'}) == 1

    assert active_vouchers_file.read_text() == ''
