#!/usr/bin/env python
# -*- coding: utf-8 -*-
import os
import stat
import tempfile

try:
    import fcntl
except ImportError:
    fcntl = None

from action.actiontype import ActionType
from action.sendtransactionaction import TransactionType
from helpers.actionhelpers import get_action
from helpers.configurationhelpers import get_app_data_dir, get_use_testnet
from helpers.hotwallethelpers import get_address_from_wallet
from helpers.loghelpers import LOG
from helpers.pricehelpers import get_btc_price
from spellbookscripts.spellbookscript import SpellbookScript
from validators.validators import valid_address, valid_bech32_address


LOG.info('loading script')

##########################################################################################################
# Voucher parameters
##########################################################################################################

# Set the account in the hot wallet to use for the Voucher service
WALLET_TYPE = 'BIP44'
BIP44_ACCOUNT = 0
ADDRESS_INDEX = 0

# Set the default fee type to use (Low, Medium, High)
FEE_TYPE = 'Medium'

# Set the notification email address
NOTIFICATION_EMAIL = 'info@valyrian.tech'

# Set the directory to use for data storage
VOUCHER_DIR = os.path.join(get_app_data_dir(), 'Voucher')
if not os.path.isdir(VOUCHER_DIR):
    os.makedirs(VOUCHER_DIR)
    LOG.info('Created Voucher dir')

# Set the amount in dollar to for each voucher
VOUCHER_AMOUNT_USD = 5.00

##########################################################################################################


def _atomic_write_lines(path, lines):
    dir_path = os.path.dirname(path)
    tmp = tempfile.NamedTemporaryFile('w', dir=dir_path, delete=False)
    tmp_path = tmp.name
    try:
        tmp.write('\n'.join(lines) + ('\n' if lines else ''))
        tmp.flush()
        os.fsync(tmp.fileno())
        tmp.close()
        if os.path.exists(path):
            mode = stat.S_IMODE(os.stat(path).st_mode)
        else:
            umask = os.umask(0)
            try:
                mode = 0o666 & ~umask
            finally:
                os.umask(umask)
        os.chmod(tmp_path, mode)
        os.replace(tmp_path, path)
    finally:
        tmp.close()
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)


def _lock(lock_file):
    if fcntl is not None:
        fcntl.flock(lock_file, fcntl.LOCK_EX)


def _unlock(lock_file):
    if fcntl is not None:
        fcntl.flock(lock_file, fcntl.LOCK_UN)


def _read_active_vouchers(active_vouchers_file):
    with open(active_vouchers_file) as data_file:
        return [line.strip() for line in data_file.readlines() if line.strip()]


def _claim_voucher(active_vouchers_file, lock_file_path, voucher):
    with open(lock_file_path, 'a+') as lock_file:
        _lock(lock_file)
        try:
            active_vouchers = _read_active_vouchers(active_vouchers_file)

            if voucher not in active_vouchers:
                return False

            remaining = [v for v in active_vouchers if v != voucher]
            _atomic_write_lines(active_vouchers_file, remaining)
            LOG.info('Valid voucher received, claiming voucher and sending transaction now')
            return True
        finally:
            _unlock(lock_file)


def _restore_voucher(active_vouchers_file, lock_file_path, voucher):
    with open(lock_file_path, 'a+') as lock_file:
        _lock(lock_file)
        try:
            active_vouchers = _read_active_vouchers(active_vouchers_file)

            if voucher not in active_vouchers:
                restored = active_vouchers + [voucher]
                _atomic_write_lines(active_vouchers_file, restored)
                LOG.warning('Redeem transaction failed, restored voucher %s to the active list' % voucher)
            else:
                LOG.info('Voucher %s is already in the active list, not restoring again' % voucher)
        finally:
            _unlock(lock_file)


class RedeemVoucher(SpellbookScript):

    def run(self, *args, **kwargs):
        LOG.info('Running Spellbook Script: %s' % os.path.splitext(os.path.basename(__file__))[0])

        if 'voucher' not in self.json:
            return self.exit_with_error(message='key "voucher" not found in http POST request')

        voucher = self.json['voucher']

        if 'address' not in self.json:
            return self.exit_with_error('key "address" not found in http POST request')

        if valid_address(address=self.json['address']) or valid_bech32_address(address=self.json['address']):
            address = self.json['address']
        else:
            return self.exit_with_error(message='Address %s is not valid!' % self.json['address'])

        # Get the current BTC price
        btc_price = get_btc_price(currency='USD')
        if btc_price is None:
            self.http_response = {'error': 'Unable to convert USD amount to BTC amount'}
            return

        amount_btc = round(number=VOUCHER_AMOUNT_USD/btc_price, ndigits=8)
        amount_sat = int(amount_btc * 1e8)

        active_vouchers_file = os.path.join(VOUCHER_DIR, 'active_vouchers.txt')
        lock_file_path = os.path.join(VOUCHER_DIR, 'active_vouchers.lock')

        # Create an empty file if it doesn't exist yet
        if not os.path.exists(active_vouchers_file):
            with open(active_vouchers_file, 'w') as output_file:
                output_file.write('')

        if not _claim_voucher(active_vouchers_file, lock_file_path, voucher):
            return self.exit_with_error(message='Invalid voucher received: %s' % voucher)

        txid = self.send_redeem_transaction(address=address, amount=amount_sat)

        if txid is not None:
            self.send_notification_email(voucher=voucher, amount_usd=VOUCHER_AMOUNT_USD, amount_sat=amount_sat, btc_price=btc_price, txid=txid)
        else:
            _restore_voucher(active_vouchers_file, lock_file_path, voucher)
            self.send_alert_email(voucher=voucher, address=address, txid=txid)
            return self.exit_with_error(message='Unable to send redeem transaction')

        self.http_response = {'txid': txid,
                              'address': address,
                              'amount_usd': VOUCHER_AMOUNT_USD,
                              'amount_sat': amount_sat}

    def cleanup(self):
        pass

    @staticmethod
    def send_redeem_transaction(address, amount):
        # Create a new action to send a custom transaction with the OP_RETURN data
        action_id = 'RedeemVoucherAction'
        action = get_action(action_id=action_id, action_type=ActionType.SENDTRANSACTION)
        action.transaction_type = TransactionType.SEND2SINGLE
        action.wallet_type = WALLET_TYPE
        action.bip44_account = BIP44_ACCOUNT
        action.bip44_index = ADDRESS_INDEX
        action.sending_address = get_address_from_wallet(account=action.bip44_account, index=action.bip44_index)
        action.receiving_address = address
        action.amount = amount
        success = action.run()

        return action.txid if success else None

    @staticmethod
    def send_alert_email(voucher, address, txid):
        # Send an email to alert me something has gone wrong
        action = get_action(action_id='alert_email', action_type=ActionType.SENDMAIL)
        action.mail_subject = 'ALERT: Redeem voucher failed'
        action.mail_recipients = NOTIFICATION_EMAIL
        action.mail_body_template = os.path.join('Voucher', 'templates', 'Alert.txt')  # The spellbook will search for the template in the 'email_templates' and in the 'apps' directory, subdirectories are allowed, just need to specify the full path as shown here
        action.mail_variables = {'VOUCHER': voucher,
                                 'ADDRESS': address,
                                 'TXID': txid,
                                 'RESTORED': 'YES'}

        return action.run()

    @staticmethod
    def send_notification_email(voucher, amount_usd, amount_sat, btc_price, txid):
        blockcypher_url = 'https://live.blockcypher.com/btc/tx/' if get_use_testnet() is False else 'https://live.blockcypher.com/btc-testnet/tx/'
        blockcypher_url += txid

        # Send an email to notify that a voucher has been redeemed
        action = get_action(action_id='alert_email', action_type=ActionType.SENDMAIL)
        action.mail_subject = 'A voucher has been redeemed'
        action.mail_recipients = NOTIFICATION_EMAIL
        action.mail_body_template = os.path.join('Voucher', 'templates', 'Notification.txt')  # The spellbook will search for the template in the 'email_templates' and in the 'apps' directory, subdirectories are allowed, just need to specify the full path as shown here
        action.mail_variables = {'VOUCHER': voucher,
                                 'AMOUNT_USD': amount_usd,
                                 'AMOUNT_SAT': amount_sat,
                                 'BTC_PRICE': btc_price,
                                 'TXID': blockcypher_url}

        return action.run()
