#!/usr/bin/env python
from unittest import mock

import pytest

from action.actiontype import ActionType
from action.sendtransactionaction import SendTransactionAction
from action.transactiontype import TransactionType


class TestSendTransactionAction:
    """Tests for SendTransactionAction"""

    def test_sendtransactionaction_init(self):
        action = SendTransactionAction('test_send_tx')
        assert action.id == 'test_send_tx'
        assert action.action_type == ActionType.SENDTRANSACTION
        assert action.fee_address is None
        assert action.fee_percentage == 0
        assert action.fee_minimum_amount == 1000
        assert action.tx_fee_type == 'High'
        assert action.tx_fee == 0
        assert action.wallet_type is None
        assert action.sending_address is None
        assert action.receiving_address is None
        assert action.amount == 0
        assert action.transaction_type == TransactionType.SEND2SINGLE
        assert action.utxo_confirmations == 1
        assert action.private_key is None
        assert action.txid is None

    @mock.patch('action.sendtransactionaction.valid_address')
    def test_sendtransactionaction_configure_fee_address(self, mock_valid_address):
        mock_valid_address.return_value = True
        action = SendTransactionAction('test_send_tx')
        action.configure(fee_address='1Robbk6PuJst6ot6ay2DcVugv8nxfJh5y')
        assert action.fee_address == '1Robbk6PuJst6ot6ay2DcVugv8nxfJh5y'

    @mock.patch('action.sendtransactionaction.valid_percentage')
    def test_sendtransactionaction_configure_fee_percentage(self, mock_valid_percentage):
        mock_valid_percentage.return_value = True
        action = SendTransactionAction('test_send_tx')
        action.configure(fee_percentage=5)
        assert action.fee_percentage == 5

    def test_sendtransactionaction_configure_wallet_type_single(self):
        action = SendTransactionAction('test_send_tx')
        action.configure(wallet_type='Single')
        assert action.wallet_type == 'Single'

    @mock.patch('action.sendtransactionaction.get_address_from_wallet')
    def test_sendtransactionaction_configure_wallet_type_bip44(self, mock_get_address):
        mock_get_address.return_value = '1BIP44Address'
        action = SendTransactionAction('test_send_tx')
        action.configure(wallet_type='BIP44', bip44_account=0, bip44_index=0)
        assert action.wallet_type == 'BIP44'

    def test_sendtransactionaction_configure_wallet_type_invalid(self):
        action = SendTransactionAction('test_send_tx')
        action.configure(wallet_type='Invalid')
        assert action.wallet_type is None

    @mock.patch('action.sendtransactionaction.valid_address')
    def test_sendtransactionaction_configure_sending_address(self, mock_valid_address):
        mock_valid_address.return_value = True
        action = SendTransactionAction('test_send_tx')
        action.configure(sending_address='1Robbk6PuJst6ot6ay2DcVugv8nxfJh5y')
        assert action.sending_address == '1Robbk6PuJst6ot6ay2DcVugv8nxfJh5y'

    def test_sendtransactionaction_configure_bip44(self):
        action = SendTransactionAction('test_send_tx')
        action.configure(bip44_account=0, bip44_index=5)
        assert action.bip44_account == 0
        assert action.bip44_index == 5

    @mock.patch('action.sendtransactionaction.valid_address')
    def test_sendtransactionaction_configure_receiving_address(self, mock_valid_address):
        mock_valid_address.return_value = True
        action = SendTransactionAction('test_send_tx')
        action.configure(receiving_address='1Robbk6PuJst6ot6ay2DcVugv8nxfJh5y')
        assert action.receiving_address == '1Robbk6PuJst6ot6ay2DcVugv8nxfJh5y'

    @mock.patch('action.sendtransactionaction.valid_xpub')
    def test_sendtransactionaction_configure_receiving_xpub(self, mock_valid_xpub):
        mock_valid_xpub.return_value = True
        action = SendTransactionAction('test_send_tx')
        action.configure(receiving_xpub='xpub123')
        assert action.receiving_xpub == 'xpub123'

    @mock.patch('action.sendtransactionaction.valid_amount')
    def test_sendtransactionaction_configure_amount(self, mock_valid_amount):
        mock_valid_amount.return_value = True
        action = SendTransactionAction('test_send_tx')
        action.configure(amount=50000)
        assert action.amount == 50000

    @mock.patch('action.sendtransactionaction.valid_amount')
    def test_sendtransactionaction_configure_minimum_amount(self, mock_valid_amount):
        mock_valid_amount.return_value = True
        action = SendTransactionAction('test_send_tx')
        action.configure(minimum_amount=10000)
        assert action.minimum_amount == 10000

    @mock.patch('action.sendtransactionaction.valid_op_return')
    def test_sendtransactionaction_configure_op_return(self, mock_valid_op_return):
        mock_valid_op_return.return_value = True
        action = SendTransactionAction('test_send_tx')
        action.configure(op_return_data='test data')
        assert action.op_return_data == 'test data'

    @mock.patch('action.sendtransactionaction.valid_transaction_type')
    def test_sendtransactionaction_configure_transaction_type(self, mock_valid_tx_type):
        mock_valid_tx_type.return_value = True
        action = SendTransactionAction('test_send_tx')
        action.configure(transaction_type='Send2Many')
        assert action.transaction_type == 'Send2Many'

    @mock.patch('action.sendtransactionaction.valid_amount')
    def test_sendtransactionaction_configure_minimum_output_value(self, mock_valid_amount):
        mock_valid_amount.return_value = True
        action = SendTransactionAction('test_send_tx')
        action.configure(minimum_output_value=546)
        assert action.minimum_output_value == 546

    @mock.patch('action.sendtransactionaction.valid_address')
    def test_sendtransactionaction_configure_registration_address(self, mock_valid_address):
        mock_valid_address.return_value = True
        action = SendTransactionAction('test_send_tx')
        action.configure(registration_address='1Robbk6PuJst6ot6ay2DcVugv8nxfJh5y')
        assert action.registration_address == '1Robbk6PuJst6ot6ay2DcVugv8nxfJh5y'

    @mock.patch('action.sendtransactionaction.valid_block_height')
    def test_sendtransactionaction_configure_registration_block_height(self, mock_valid_block_height):
        mock_valid_block_height.return_value = True
        action = SendTransactionAction('test_send_tx')
        action.configure(registration_block_height=700000)
        assert action.registration_block_height == 700000

    @mock.patch('action.sendtransactionaction.valid_xpub')
    def test_sendtransactionaction_configure_registration_xpub(self, mock_valid_xpub):
        mock_valid_xpub.return_value = True
        action = SendTransactionAction('test_send_tx')
        action.configure(registration_xpub='xpub456')
        assert action.registration_xpub == 'xpub456'

    @mock.patch('action.sendtransactionaction.valid_distribution')
    def test_sendtransactionaction_configure_distribution(self, mock_valid_distribution):
        mock_valid_distribution.return_value = True
        action = SendTransactionAction('test_send_tx')
        distribution = {'addr1': 50, 'addr2': 50}
        action.configure(distribution=distribution)
        assert action.distribution == distribution

    def test_sendtransactionaction_configure_tx_fee_type(self):
        for fee_type in ['High', 'Medium', 'Low', 'Fixed']:
            action = SendTransactionAction('test_send_tx')
            action.configure(tx_fee_type=fee_type)
            assert action.tx_fee_type == fee_type

        action_invalid = SendTransactionAction('test_send_tx')
        action_invalid.configure(tx_fee_type='Invalid')
        assert action_invalid.tx_fee_type == 'High'  # default

    @mock.patch('action.sendtransactionaction.valid_amount')
    def test_sendtransactionaction_configure_tx_fee_fixed(self, mock_valid_amount):
        mock_valid_amount.return_value = True
        action = SendTransactionAction('test_send_tx')
        action.configure(tx_fee_type='Fixed', tx_fee=100)
        assert action.tx_fee == 100

    @mock.patch('action.sendtransactionaction.valid_amount')
    def test_sendtransactionaction_configure_utxo_confirmations(self, mock_valid_amount):
        mock_valid_amount.return_value = True
        action = SendTransactionAction('test_send_tx')
        action.configure(utxo_confirmations=6)
        assert action.utxo_confirmations == 6

    def test_sendtransactionaction_configure_private_key(self):
        action = SendTransactionAction('test_send_tx')
        with pytest.raises(ValueError) as exc_info:
            action.configure(private_key='L1234567890abcdef')
        assert 'L1234567890abcdef' not in str(exc_info.value)

    @mock.patch('action.sendtransactionaction.get_address_from_wallet')
    def test_sendtransactionaction_configure_bip44_wallet(self, mock_get_address):
        mock_get_address.return_value = '1BIP44Address'
        action = SendTransactionAction('test_send_tx')
        action.configure(wallet_type='BIP44', bip44_account=0, bip44_index=0)
        assert action.wallet_type == 'BIP44'
        assert action.sending_address == '1BIP44Address'
        mock_get_address.assert_called_once_with(0, 0)

    def test_sendtransactionaction_json_encodable(self):
        action = SendTransactionAction('test_send_tx')
        action.configure(created=1609459200)
        action.fee_address = 'fee_addr'
        action.fee_percentage = 5
        action.wallet_type = 'Single'
        action.sending_address = 'send_addr'
        action.receiving_address = 'recv_addr'
        action.amount = 50000
        action.transaction_type = 'Send2Single'
        action.private_key = 'L1234567890abcdef'
        
        result = action.json_encodable()
        assert result['id'] == 'test_send_tx'
        assert result['action_type'] == ActionType.SENDTRANSACTION
        assert result['fee_address'] == 'fee_addr'
        assert result['fee_percentage'] == 5
        assert result['wallet_type'] == 'Single'
        assert result['sending_address'] == 'send_addr'
        assert result['receiving_address'] == 'recv_addr'
        assert result['amount'] == 50000
        assert result['transaction_type'] == 'Send2Single'

    def test_sendtransactionaction_json_encodable_no_private_key(self):
        action = SendTransactionAction('test_send_tx')
        action.private_key = 'L1234567890abcdef'
        result = action.json_encodable()
        assert 'private_key' not in result
        assert 'L1234567890abcdef' not in str(result)

    @mock.patch('action.sendtransactionaction.valid_address')
    @mock.patch('action.sendtransactionaction.valid_amount')
    def test_sendtransactionaction_save_reload_round_trip_drops_private_key(self, mock_valid_amount, mock_valid_address, tmp_path):
        """A private key is not persisted: save->reload drops it and the JSON never contains it."""
        import os

        from helpers.actionhelpers import get_action

        mock_valid_address.return_value = True
        mock_valid_amount.return_value = True

        actions_dir = str(tmp_path)
        with mock.patch('helpers.actionhelpers.ACTIONS_DIR', actions_dir), \
                mock.patch('action.action.ACTIONS_DIR', actions_dir):
            action = SendTransactionAction('round_trip_action')
            action.configure(sending_address='1SendingAddress', amount=50000)
            action.private_key = 'L1234567890abcdef'
            action.save()

            reloaded = get_action('round_trip_action')

            assert reloaded.sending_address == '1SendingAddress'
            assert reloaded.amount == 50000
            assert reloaded.private_key is None

            with open(os.path.join(actions_dir, 'round_trip_action.json')) as action_file:
                persisted = action_file.read()
            assert 'private_key' not in persisted
            assert 'L1234567890abcdef' not in persisted

    def test_sendtransactionaction_run_no_sending_address(self):
        action = SendTransactionAction('test_send_tx')
        result = action.run()
        assert not result

    def test_sendtransactionaction_calculate_spellbook_fee_no_fee(self):
        action = SendTransactionAction('test_send_tx')
        action.fee_percentage = 0
        action.fee_address = None
        fee = action.calculate_spellbook_fee(100000)
        assert fee == 0

    def test_sendtransactionaction_calculate_spellbook_fee_with_percentage(self):
        action = SendTransactionAction('test_send_tx')
        action.fee_percentage = 5
        action.fee_address = '1FeeAddress'
        action.amount = 0  # sending all
        fee = action.calculate_spellbook_fee(100000)
        assert fee == 5000  # 5% of 100000

    def test_sendtransactionaction_calculate_spellbook_fee_minimum(self):
        action = SendTransactionAction('test_send_tx')
        action.fee_percentage = 1
        action.fee_address = '1FeeAddress'
        action.fee_minimum_amount = 2000
        action.amount = 0
        fee = action.calculate_spellbook_fee(10000)  # 1% = 100, but minimum is 2000
        assert fee == 2000

    def test_sendtransactionaction_calculate_spellbook_fee_specific_amount(self):
        action = SendTransactionAction('test_send_tx')
        action.fee_percentage = 10
        action.fee_address = '1FeeAddress'
        action.amount = 50000  # specific amount
        fee = action.calculate_spellbook_fee(100000)
        assert fee == 5000  # 10% of 50000 (amount), not 100000 (total)

    def test_sendtransactionaction_construct_transaction_outputs_empty(self):
        outputs = SendTransactionAction.construct_transaction_outputs()
        assert outputs == []

    def test_sendtransactionaction_is_fee_acceptable(self):
        action = SendTransactionAction('test_send_tx')
        # Default max fee percentage from config
        with mock.patch('action.sendtransactionaction.get_max_tx_fee_percentage', return_value=10):
            # 5% fee should be acceptable
            assert action.is_fee_acceptable(5000, 100000)
            # 15% fee should not be acceptable
            assert not action.is_fee_acceptable(15000, 100000)

    def test_sendtransactionaction_log_transaction_info(self):
        action = SendTransactionAction('test_send_tx')
        # Just verify it doesn't raise an error
        tx_inputs = [{'address': '1Test', 'value': 50000, 'output': 'hash:0', 'confirmations': 6}]
        tx_outputs = [{'address': '1Recv', 'value': 49000}]
        action.log_transaction_info(tx_inputs=tx_inputs, tx_outputs=tx_outputs)

    @mock.patch('action.sendtransactionaction.valid_address')
    @mock.patch('action.sendtransactionaction.valid_amount')
    def test_sendtransactionaction_get_distribution_send2single(self, mock_valid_amount, mock_valid_address):
        mock_valid_amount.return_value = True
        mock_valid_address.return_value = True
        action = SendTransactionAction('test_send_tx')
        action.receiving_address = '1RecvAddress'
        distribution = action.get_distribution('Send2Single', 50000)
        assert distribution == {'1RecvAddress': 50000}

    @mock.patch('action.sendtransactionaction.valid_amount')
    def test_sendtransactionaction_get_distribution_invalid_amount(self, mock_valid_amount):
        mock_valid_amount.return_value = False
        action = SendTransactionAction('test_send_tx')
        with pytest.raises(Exception) as exc_info:
            action.get_distribution('Send2Single', 0)
        assert 'invalid sending_amount' in str(exc_info.value)

    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.valid_address')
    def test_sendtransactionaction_get_distribution_send2single_invalid_address(self, mock_valid_address, mock_valid_amount):
        mock_valid_amount.return_value = True
        mock_valid_address.return_value = False
        action = SendTransactionAction('test_send_tx')
        action.receiving_address = 'invalid'
        with pytest.raises(Exception) as exc_info:
            action.get_distribution('Send2Single', 50000)
        assert 'invalid receiving_address' in str(exc_info.value)

    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.valid_distribution')
    def test_sendtransactionaction_get_distribution_send2many(self, mock_valid_distribution, mock_valid_amount):
        mock_valid_amount.return_value = True
        mock_valid_distribution.return_value = True
        action = SendTransactionAction('test_send_tx')
        action.distribution = {'addr1': 50, 'addr2': 50}
        distribution = action.get_distribution('Send2Many', 50000)
        assert distribution == {'addr1': 50, 'addr2': 50}

    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.valid_distribution')
    def test_sendtransactionaction_get_distribution_send2many_invalid(self, mock_valid_distribution, mock_valid_amount):
        mock_valid_amount.return_value = True
        mock_valid_distribution.return_value = False
        action = SendTransactionAction('test_send_tx')
        action.distribution = None
        with pytest.raises(Exception) as exc_info:
            action.get_distribution('Send2Many', 50000)
        assert 'invalid distribution' in str(exc_info.value)

    @mock.patch('action.sendtransactionaction.get_hot_wallet')
    def test_sendtransactionaction_get_private_key_single(self, mock_get_hot_wallet):
        mock_get_hot_wallet.return_value = {'1SendAddress': 'private_key_123'}
        action = SendTransactionAction('test_send_tx')
        action.wallet_type = 'Single'
        action.sending_address = '1SendAddress'
        keys = action.get_private_key()
        assert keys == {'1SendAddress': 'private_key_123'}

    @mock.patch('action.sendtransactionaction.get_hot_wallet')
    def test_sendtransactionaction_get_private_key_single_not_found(self, mock_get_hot_wallet):
        mock_get_hot_wallet.return_value = {'1OtherAddress': 'other_key'}
        action = SendTransactionAction('test_send_tx')
        action.wallet_type = 'Single'
        action.sending_address = '1SendAddress'
        keys = action.get_private_key()
        assert keys == {}

    @mock.patch('action.sendtransactionaction.get_private_key')
    @mock.patch('action.sendtransactionaction.get_xpriv_key')
    @mock.patch('action.sendtransactionaction.get_hot_wallet')
    def test_sendtransactionaction_get_private_key_bip44(self, mock_get_hot_wallet, mock_get_xpriv, mock_get_priv):
        mock_get_hot_wallet.return_value = {'mnemonic': ['word1', 'word2'], 'passphrase': 'pass'}
        mock_get_xpriv.return_value = 'xpriv_key'
        mock_get_priv.return_value = {'1BIP44Address': 'bip44_private_key'}
        
        action = SendTransactionAction('test_send_tx')
        action.wallet_type = 'BIP44'
        action.bip44_account = 0
        action.bip44_index = 0
        keys = action.get_private_key()
        
        assert keys == {'1BIP44Address': 'bip44_private_key'}
        mock_get_xpriv.assert_called_once_with(mnemonic='word1 word2', passphrase='pass', account=0)
        mock_get_priv.assert_called_once_with('xpriv_key', 0)

    @mock.patch('action.sendtransactionaction.get_hot_wallet')
    def test_sendtransactionaction_get_private_key_unknown_wallet_type(self, mock_get_hot_wallet):
        mock_get_hot_wallet.return_value = {}
        action = SendTransactionAction('test_send_tx')
        action.wallet_type = 'Unknown'
        with pytest.raises(NotImplementedError) as exc_info:
            action.get_private_key()
        assert 'Unknown wallet type' in str(exc_info.value)


class TestSendTransactionActionRun:
    """Tests for SendTransactionAction run method"""

    @mock.patch('action.sendtransactionaction.utxos')
    def test_run_utxos_error(self, mock_utxos):
        """Test run when utxos returns error"""
        mock_utxos.return_value = {'error': 'API error'}
        action = SendTransactionAction('test_send_tx')
        action.sending_address = '1TestAddress'
        result = action.run()
        assert not result

    @mock.patch('action.sendtransactionaction.utxos')
    def test_run_no_utxos(self, mock_utxos):
        """Test run when no utxos found"""
        mock_utxos.return_value = {'utxos': []}
        action = SendTransactionAction('test_send_tx')
        action.sending_address = '1TestAddress'
        result = action.run()
        assert not result

    @mock.patch('action.sendtransactionaction.utxos')
    def test_run_minimum_amount_not_met(self, mock_utxos):
        """Test run when minimum amount is not met"""
        mock_utxos.return_value = {'utxos': [
            {'value': 5000, 'output_hash': 'hash1', 'output_n': 0, 'confirmations': 6}
        ]}
        action = SendTransactionAction('test_send_tx')
        action.sending_address = '1TestAddress'
        action.minimum_amount = 10000
        result = action.run()
        assert not result

    @mock.patch('action.sendtransactionaction.utxos')
    @mock.patch('action.sendtransactionaction.valid_address')
    @mock.patch('action.sendtransactionaction.valid_amount')
    def test_run_spellbook_fee_exceeds_input(self, mock_valid_amount, mock_valid_address, mock_utxos):
        """Test run when spellbook fee exceeds total input"""
        mock_utxos.return_value = {'utxos': [
            {'value': 1000, 'output_hash': 'hash1', 'output_n': 0, 'confirmations': 6}
        ]}
        mock_valid_address.return_value = True
        mock_valid_amount.return_value = True
        action = SendTransactionAction('test_send_tx')
        action.sending_address = '1TestAddress'
        action.fee_address = '1FeeAddress'
        action.fee_percentage = 200  # 200% fee
        action.amount = 0
        result = action.run()
        assert not result

    @mock.patch('action.sendtransactionaction.utxos')
    @mock.patch('action.sendtransactionaction.valid_address')
    @mock.patch('action.sendtransactionaction.valid_amount')
    def test_run_amount_plus_fee_exceeds_input(self, mock_valid_amount, mock_valid_address, mock_utxos):
        """Test run when amount plus fee exceeds total input"""
        mock_utxos.return_value = {'utxos': [
            {'value': 10000, 'output_hash': 'hash1', 'output_n': 0, 'confirmations': 6}
        ]}
        mock_valid_address.return_value = True
        mock_valid_amount.return_value = True
        action = SendTransactionAction('test_send_tx')
        action.sending_address = '1TestAddress'
        action.fee_address = '1FeeAddress'
        action.fee_percentage = 10
        action.amount = 15000  # More than available
        result = action.run()
        assert not result


class TestTransactionInput:
    """Tests for TransactionInput class"""

    def test_transaction_input_init(self):
        from action.sendtransactionaction import TransactionInput
        tx_input = TransactionInput(
            address='1TestAddress',
            value=50000,
            output_hash='abc123',
            output_n=0,
            confirmations=6
        )
        assert tx_input.address == '1TestAddress'
        assert tx_input.value == 50000
        assert tx_input.output_hash == 'abc123'
        assert tx_input.output_n == 0
        assert tx_input.confirmations == 6
        assert tx_input.output == 'abc123:0'


class TestTransactionOutput:
    """Tests for TransactionOutput class"""

    def test_transaction_output_init(self):
        from action.sendtransactionaction import TransactionOutput
        tx_output = TransactionOutput(address='1RecvAddress', amount=45000)
        assert tx_output.address == '1RecvAddress'
        assert tx_output.value == 45000


class TestConstructTransactionOutputs:
    """Tests for construct_transaction_outputs static method"""

    def test_with_receiving_outputs(self):
        from action.sendtransactionaction import (
            SendTransactionAction,
            TransactionOutput,
        )
        receiving = [TransactionOutput('addr1', 10000), TransactionOutput('addr2', 20000)]
        outputs = SendTransactionAction.construct_transaction_outputs(receiving_outputs=receiving)
        assert len(outputs) == 2
        assert outputs[0]['address'] == 'addr1'
        assert outputs[1]['address'] == 'addr2'

    def test_with_change_output(self):
        from action.sendtransactionaction import (
            SendTransactionAction,
            TransactionOutput,
        )
        receiving = [TransactionOutput('addr1', 10000)]
        change = TransactionOutput('change_addr', 5000)
        outputs = SendTransactionAction.construct_transaction_outputs(
            receiving_outputs=receiving, change_output=change
        )
        assert len(outputs) == 2
        # Change should be first
        assert outputs[0]['address'] == 'change_addr'
        assert outputs[1]['address'] == 'addr1'

    def test_with_spellbook_fee_output(self):
        from action.sendtransactionaction import (
            SendTransactionAction,
            TransactionOutput,
        )
        receiving = [TransactionOutput('addr1', 10000)]
        fee = TransactionOutput('fee_addr', 1000)
        outputs = SendTransactionAction.construct_transaction_outputs(
            receiving_outputs=receiving, spellbook_fee_output=fee
        )
        assert len(outputs) == 2
        # Fee should be last
        assert outputs[0]['address'] == 'addr1'
        assert outputs[1]['address'] == 'fee_addr'

    def test_with_zero_value_outputs(self):
        from action.sendtransactionaction import (
            SendTransactionAction,
            TransactionOutput,
        )
        receiving = [TransactionOutput('addr1', 0)]  # Zero value
        change = TransactionOutput('change_addr', 0)  # Zero value
        outputs = SendTransactionAction.construct_transaction_outputs(
            receiving_outputs=receiving, change_output=change
        )
        # Zero value outputs should be excluded
        assert len(outputs) == 0

    def test_with_all_outputs(self):
        from action.sendtransactionaction import (
            SendTransactionAction,
            TransactionOutput,
        )
        receiving = [TransactionOutput('addr1', 10000), TransactionOutput('addr2', 20000)]
        change = TransactionOutput('change_addr', 5000)
        fee = TransactionOutput('fee_addr', 1000)
        outputs = SendTransactionAction.construct_transaction_outputs(
            receiving_outputs=receiving, change_output=change, spellbook_fee_output=fee
        )
        assert len(outputs) == 4
        # Order: change, receiving, fee
        assert outputs[0]['address'] == 'change_addr'
        assert outputs[1]['address'] == 'addr1'
        assert outputs[2]['address'] == 'addr2'
        assert outputs[3]['address'] == 'fee_addr'


class TestGetDistributionAdvanced:
    """Advanced tests for get_distribution method"""

    @mock.patch('action.sendtransactionaction.valid_amount')
    def test_get_distribution_unknown_type(self, mock_valid_amount):
        mock_valid_amount.return_value = True
        action = SendTransactionAction('test_send_tx')
        with pytest.raises(NotImplementedError) as exc_info:
            action.get_distribution('UnknownType', 50000)
        assert 'Unknown transaction type' in str(exc_info.value)

    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.valid_address')
    @mock.patch('action.sendtransactionaction.valid_block_height')
    @mock.patch('action.sendtransactionaction.get_sil')
    def test_get_distribution_send2sil(self, mock_get_sil, mock_valid_height, mock_valid_address, mock_valid_amount):
        mock_valid_amount.return_value = True
        mock_valid_address.return_value = True
        mock_valid_height.return_value = True
        mock_get_sil.return_value = {'SIL': [('addr1', 50), ('addr2', 50)]}
        
        action = SendTransactionAction('test_send_tx')
        action.registration_address = '1RegAddress'
        action.registration_block_height = 700000
        distribution = action.get_distribution('Send2SIL', 50000)
        
        assert distribution == {'addr1': 50, 'addr2': 50}

    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.valid_address')
    @mock.patch('action.sendtransactionaction.valid_block_height')
    @mock.patch('action.sendtransactionaction.get_sil')
    def test_get_distribution_send2sil_invalid_data(self, mock_get_sil, mock_valid_height, mock_valid_address, mock_valid_amount):
        mock_valid_amount.return_value = True
        mock_valid_address.return_value = True
        mock_valid_height.return_value = True
        mock_get_sil.return_value = {'error': 'SIL not found'}
        
        action = SendTransactionAction('test_send_tx')
        action.registration_address = '1RegAddress'
        action.registration_block_height = 700000
        
        with pytest.raises(Exception) as exc_info:
            action.get_distribution('Send2SIL', 50000)
        assert 'invalid SIL' in str(exc_info.value)

    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.valid_address')
    @mock.patch('action.sendtransactionaction.valid_xpub')
    @mock.patch('action.sendtransactionaction.valid_block_height')
    @mock.patch('action.sendtransactionaction.get_lbl')
    def test_get_distribution_send2lbl(self, mock_get_lbl, mock_valid_height, mock_valid_xpub, mock_valid_address, mock_valid_amount):
        mock_valid_amount.return_value = True
        mock_valid_address.return_value = True
        mock_valid_xpub.return_value = True
        mock_valid_height.return_value = True
        mock_get_lbl.return_value = {'LBL': [('addr1', 60), ('addr2', 40)]}
        
        action = SendTransactionAction('test_send_tx')
        action.registration_address = '1RegAddress'
        action.registration_xpub = 'xpub123'
        action.registration_block_height = 700000
        distribution = action.get_distribution('Send2LBL', 50000)
        
        assert distribution == {'addr1': 60, 'addr2': 40}

    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.valid_address')
    @mock.patch('action.sendtransactionaction.valid_xpub')
    @mock.patch('action.sendtransactionaction.valid_block_height')
    @mock.patch('action.sendtransactionaction.get_lrl')
    def test_get_distribution_send2lrl(self, mock_get_lrl, mock_valid_height, mock_valid_xpub, mock_valid_address, mock_valid_amount):
        mock_valid_amount.return_value = True
        mock_valid_address.return_value = True
        mock_valid_xpub.return_value = True
        mock_valid_height.return_value = True
        mock_get_lrl.return_value = {'LRL': [('addr1', 70), ('addr2', 30)]}
        
        action = SendTransactionAction('test_send_tx')
        action.registration_address = '1RegAddress'
        action.registration_xpub = 'xpub123'
        action.registration_block_height = 700000
        distribution = action.get_distribution('Send2LRL', 50000)
        
        assert distribution == {'addr1': 70, 'addr2': 30}

    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.valid_address')
    @mock.patch('action.sendtransactionaction.valid_xpub')
    @mock.patch('action.sendtransactionaction.valid_block_height')
    @mock.patch('action.sendtransactionaction.get_lsl')
    def test_get_distribution_send2lsl(self, mock_get_lsl, mock_valid_height, mock_valid_xpub, mock_valid_address, mock_valid_amount):
        mock_valid_amount.return_value = True
        mock_valid_address.return_value = True
        mock_valid_xpub.return_value = True
        mock_valid_height.return_value = True
        mock_get_lsl.return_value = {'LSL': [('addr1', 80), ('addr2', 20)]}
        
        action = SendTransactionAction('test_send_tx')
        action.registration_address = '1RegAddress'
        action.registration_xpub = 'xpub123'
        action.registration_block_height = 700000
        distribution = action.get_distribution('Send2LSL', 50000)
        
        assert distribution == {'addr1': 80, 'addr2': 20}


class TestGetReceivingOutputs:
    """Tests for get_receiving_outputs method"""

    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.valid_address')
    def test_get_receiving_outputs_single(self, mock_valid_address, mock_valid_amount):
        mock_valid_amount.return_value = True
        mock_valid_address.return_value = True
        
        action = SendTransactionAction('test_send_tx')
        action.receiving_address = '1RecvAddress'
        action.transaction_type = 'Send2Single'
        action.minimum_output_value = 546
        
        outputs = action.get_receiving_outputs(50000)
        
        assert len(outputs) == 1
        assert outputs[0].address == '1RecvAddress'
        assert outputs[0].value == 50000

    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.valid_distribution')
    def test_get_receiving_outputs_excludes_small_outputs(self, mock_valid_distribution, mock_valid_amount):
        mock_valid_amount.return_value = True
        mock_valid_distribution.return_value = True
        
        action = SendTransactionAction('test_send_tx')
        action.distribution = {'addr1': 99, 'addr2': 1}  # addr2 gets 1% = 500 satoshis
        action.transaction_type = 'Send2Many'
        action.minimum_output_value = 546  # Dust limit
        
        outputs = action.get_receiving_outputs(50000)
        
        # addr2 should be excluded because 1% of 50000 = 500 < 546
        assert len(outputs) == 1
        assert outputs[0].address == 'addr1'

    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.valid_distribution')
    def test_get_receiving_outputs_handles_rounding(self, mock_valid_distribution, mock_valid_amount):
        mock_valid_amount.return_value = True
        mock_valid_distribution.return_value = True
        
        action = SendTransactionAction('test_send_tx')
        action.distribution = {'addr1': 33, 'addr2': 33, 'addr3': 34}
        action.transaction_type = 'Send2Many'
        action.minimum_output_value = 1
        
        outputs = action.get_receiving_outputs(100)
        
        # Total should equal 100 even with rounding
        total = sum(o.value for o in outputs)
        assert total == 100


class TestLogTransactionInfo:
    """Tests for log_transaction_info method"""

    def test_log_transaction_info_send_all(self):
        action = SendTransactionAction('test_send_tx')
        action.amount = 0  # Send all
        action.transaction_type = 'Send2Single'
        
        tx_inputs = [{'address': '1Send', 'value': 50000, 'output': 'hash:0', 'confirmations': 6}]
        tx_outputs = [{'address': '1Recv', 'value': 49000}]
        
        # Should not raise
        action.log_transaction_info(tx_inputs, tx_outputs)

    def test_log_transaction_info_specific_amount(self):
        action = SendTransactionAction('test_send_tx')
        action.amount = 30000  # Specific amount
        action.transaction_type = 'Send2Single'
        
        tx_inputs = [{'address': '1Send', 'value': 50000, 'output': 'hash:0', 'confirmations': 6}]
        tx_outputs = [{'address': '1Recv', 'value': 30000}, {'address': '1Change', 'value': 19000}]
        
        # Should not raise
        action.log_transaction_info(tx_inputs, tx_outputs)

    def test_log_transaction_info_with_op_return(self):
        action = SendTransactionAction('test_send_tx')
        action.amount = 0
        action.transaction_type = 'Send2Single'
        action.op_return_data = 'Test OP_RETURN data'
        
        tx_inputs = [{'address': '1Send', 'value': 50000, 'output': 'hash:0', 'confirmations': 6}]
        tx_outputs = [{'address': '1Recv', 'value': 49000}]
        
        # Should not raise
        action.log_transaction_info(tx_inputs, tx_outputs)


class TestIsFeeAcceptable:
    """Tests for is_fee_acceptable static method"""

    @mock.patch('action.sendtransactionaction.get_max_tx_fee_percentage', return_value=0)
    def test_is_fee_acceptable_no_limit(self, mock_max_fee):
        """Test when max fee percentage is 0 (no limit)"""
        result = SendTransactionAction.is_fee_acceptable(50000, 100000)
        assert result

    @mock.patch('action.sendtransactionaction.get_max_tx_fee_percentage', return_value=10)
    def test_is_fee_acceptable_within_limit(self, mock_max_fee):
        """Test when fee is within limit"""
        result = SendTransactionAction.is_fee_acceptable(5000, 100000)  # 5%
        assert result

    @mock.patch('action.sendtransactionaction.get_max_tx_fee_percentage', return_value=10)
    def test_is_fee_acceptable_exceeds_limit(self, mock_max_fee):
        """Test when fee exceeds limit"""
        result = SendTransactionAction.is_fee_acceptable(15000, 100000)  # 15%
        assert not result


class TestSendTransactionActionRunDeep:
    """Tests for deeper run method paths"""

    @mock.patch('action.sendtransactionaction.push_tx')
    @mock.patch('action.sendtransactionaction.txhash', return_value='abc123')
    @mock.patch('action.sendtransactionaction.make_custom_tx', return_value='deadbeef')
    @mock.patch('action.sendtransactionaction.get_high_priority_fee', return_value=10)
    @mock.patch('action.sendtransactionaction.get_private_key')
    @mock.patch('action.sendtransactionaction.get_hot_wallet')
    @mock.patch('action.sendtransactionaction.utxos')
    @mock.patch('action.sendtransactionaction.valid_address')
    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.get_max_tx_fee_percentage', return_value=0)
    def test_run_success_send_all(self, mock_max_fee, mock_valid_amount, mock_valid_address, mock_utxos,
                                   mock_get_hot_wallet, mock_get_priv, mock_high_fee, mock_make_tx, mock_txhash, mock_push):
        """Test successful run sending all funds"""
        mock_utxos.return_value = {'utxos': [
            {'value': 100000, 'output_hash': 'hash1', 'output_n': 0, 'confirmations': 6}
        ]}
        mock_valid_address.return_value = True
        mock_valid_amount.return_value = True
        mock_get_hot_wallet.return_value = {'1TestAddress': 'priv_key_1'}
        mock_get_priv.return_value = {'1TestAddress': 'priv_key_1'}
        mock_push.return_value = {'success': True}

        action = SendTransactionAction('test_send_tx')
        action.sending_address = '1TestAddress'
        action.receiving_address = '1RecvAddress'
        action.wallet_type = 'Single'
        action.amount = 0
        action.transaction_type = 'Send2Single'
        result = action.run()
        assert result
        assert action.txid == 'abc123'

    @mock.patch('action.sendtransactionaction.push_tx')
    @mock.patch('action.sendtransactionaction.txhash', return_value='abc123')
    @mock.patch('action.sendtransactionaction.make_custom_tx', return_value='deadbeef')
    @mock.patch('action.sendtransactionaction.get_medium_priority_fee', return_value=5)
    @mock.patch('action.sendtransactionaction.get_private_key')
    @mock.patch('action.sendtransactionaction.get_hot_wallet')
    @mock.patch('action.sendtransactionaction.utxos')
    @mock.patch('action.sendtransactionaction.valid_address')
    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.get_max_tx_fee_percentage', return_value=0)
    def test_run_success_medium_fee(self, mock_max_fee, mock_valid_amount, mock_valid_address, mock_utxos,
                                     mock_get_hot_wallet, mock_get_priv, mock_med_fee, mock_make_tx, mock_txhash, mock_push):
        """Test successful run with medium fee type"""
        mock_utxos.return_value = {'utxos': [
            {'value': 100000, 'output_hash': 'hash1', 'output_n': 0, 'confirmations': 6}
        ]}
        mock_valid_address.return_value = True
        mock_valid_amount.return_value = True
        mock_get_hot_wallet.return_value = {'1TestAddress': 'priv_key_1'}
        mock_get_priv.return_value = {'1TestAddress': 'priv_key_1'}
        mock_push.return_value = {'success': True}

        action = SendTransactionAction('test_send_tx')
        action.sending_address = '1TestAddress'
        action.receiving_address = '1RecvAddress'
        action.wallet_type = 'Single'
        action.amount = 0
        action.transaction_type = 'Send2Single'
        action.tx_fee_type = 'Medium'
        result = action.run()
        assert result

    @mock.patch('action.sendtransactionaction.push_tx')
    @mock.patch('action.sendtransactionaction.txhash', return_value='abc123')
    @mock.patch('action.sendtransactionaction.make_custom_tx', return_value='deadbeef')
    @mock.patch('action.sendtransactionaction.get_low_priority_fee', return_value=2)
    @mock.patch('action.sendtransactionaction.get_private_key')
    @mock.patch('action.sendtransactionaction.get_hot_wallet')
    @mock.patch('action.sendtransactionaction.utxos')
    @mock.patch('action.sendtransactionaction.valid_address')
    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.get_max_tx_fee_percentage', return_value=0)
    def test_run_success_low_fee(self, mock_max_fee, mock_valid_amount, mock_valid_address, mock_utxos,
                                  mock_get_hot_wallet, mock_get_priv, mock_low_fee, mock_make_tx, mock_txhash, mock_push):
        """Test successful run with low fee type"""
        mock_utxos.return_value = {'utxos': [
            {'value': 100000, 'output_hash': 'hash1', 'output_n': 0, 'confirmations': 6}
        ]}
        mock_valid_address.return_value = True
        mock_valid_amount.return_value = True
        mock_get_hot_wallet.return_value = {'1TestAddress': 'priv_key_1'}
        mock_get_priv.return_value = {'1TestAddress': 'priv_key_1'}
        mock_push.return_value = {'success': True}

        action = SendTransactionAction('test_send_tx')
        action.sending_address = '1TestAddress'
        action.receiving_address = '1RecvAddress'
        action.wallet_type = 'Single'
        action.amount = 0
        action.transaction_type = 'Send2Single'
        action.tx_fee_type = 'Low'
        result = action.run()
        assert result

    @mock.patch('action.sendtransactionaction.push_tx')
    @mock.patch('action.sendtransactionaction.txhash', return_value='abc123')
    @mock.patch('action.sendtransactionaction.make_custom_tx', return_value='deadbeef')
    @mock.patch('action.sendtransactionaction.get_private_key')
    @mock.patch('action.sendtransactionaction.get_hot_wallet')
    @mock.patch('action.sendtransactionaction.utxos')
    @mock.patch('action.sendtransactionaction.valid_address')
    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.get_max_tx_fee_percentage', return_value=0)
    def test_run_success_fixed_fee(self, mock_max_fee, mock_valid_amount, mock_valid_address, mock_utxos,
                                    mock_get_hot_wallet, mock_get_priv, mock_make_tx, mock_txhash, mock_push):
        """Test successful run with fixed fee type"""
        mock_utxos.return_value = {'utxos': [
            {'value': 100000, 'output_hash': 'hash1', 'output_n': 0, 'confirmations': 6}
        ]}
        mock_valid_address.return_value = True
        mock_valid_amount.return_value = True
        mock_get_hot_wallet.return_value = {'1TestAddress': 'priv_key_1'}
        mock_get_priv.return_value = {'1TestAddress': 'priv_key_1'}
        mock_push.return_value = {'success': True}

        action = SendTransactionAction('test_send_tx')
        action.sending_address = '1TestAddress'
        action.receiving_address = '1RecvAddress'
        action.wallet_type = 'Single'
        action.amount = 0
        action.transaction_type = 'Send2Single'
        action.tx_fee_type = 'Fixed'
        action.tx_fee = 5
        result = action.run()
        assert result

    @mock.patch('action.sendtransactionaction.make_custom_tx', return_value=None)
    @mock.patch('action.sendtransactionaction.get_high_priority_fee', return_value=10)
    @mock.patch('action.sendtransactionaction.get_private_key')
    @mock.patch('action.sendtransactionaction.get_hot_wallet')
    @mock.patch('action.sendtransactionaction.utxos')
    @mock.patch('action.sendtransactionaction.valid_address')
    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.get_max_tx_fee_percentage', return_value=0)
    def test_run_make_custom_tx_returns_none(self, mock_max_fee, mock_valid_amount, mock_valid_address, mock_utxos,
                                              mock_get_hot_wallet, mock_get_priv, mock_high_fee, mock_make_tx):
        """Test run when first make_custom_tx returns None"""
        mock_utxos.return_value = {'utxos': [
            {'value': 100000, 'output_hash': 'hash1', 'output_n': 0, 'confirmations': 6}
        ]}
        mock_valid_address.return_value = True
        mock_valid_amount.return_value = True
        mock_get_hot_wallet.return_value = {'1TestAddress': 'priv_key_1'}
        mock_get_priv.return_value = {'1TestAddress': 'priv_key_1'}

        action = SendTransactionAction('test_send_tx')
        action.sending_address = '1TestAddress'
        action.receiving_address = '1RecvAddress'
        action.wallet_type = 'Single'
        action.amount = 0
        action.transaction_type = 'Send2Single'
        result = action.run()
        assert not result

    @mock.patch('action.sendtransactionaction.push_tx', return_value={'success': False, 'error': 'Broadcast failed'})
    @mock.patch('action.sendtransactionaction.txhash', return_value='abc123')
    @mock.patch('action.sendtransactionaction.make_custom_tx', return_value='deadbeef')
    @mock.patch('action.sendtransactionaction.get_high_priority_fee', return_value=10)
    @mock.patch('action.sendtransactionaction.get_private_key')
    @mock.patch('action.sendtransactionaction.get_hot_wallet')
    @mock.patch('action.sendtransactionaction.utxos')
    @mock.patch('action.sendtransactionaction.valid_address')
    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.get_max_tx_fee_percentage', return_value=0)
    def test_run_push_tx_fails(self, mock_max_fee, mock_valid_amount, mock_valid_address, mock_utxos,
                                mock_get_hot_wallet, mock_get_priv, mock_high_fee, mock_make_tx, mock_txhash, mock_push):
        """Test run when push_tx fails"""
        mock_utxos.return_value = {'utxos': [
            {'value': 100000, 'output_hash': 'hash1', 'output_n': 0, 'confirmations': 6}
        ]}
        mock_valid_address.return_value = True
        mock_valid_amount.return_value = True
        mock_get_hot_wallet.return_value = {'1TestAddress': 'priv_key_1'}
        mock_get_priv.return_value = {'1TestAddress': 'priv_key_1'}

        action = SendTransactionAction('test_send_tx')
        action.sending_address = '1TestAddress'
        action.receiving_address = '1RecvAddress'
        action.wallet_type = 'Single'
        action.amount = 0
        action.transaction_type = 'Send2Single'
        result = action.run()
        assert not result

    @mock.patch('action.sendtransactionaction.utxos')
    @mock.patch('action.sendtransactionaction.valid_address')
    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.get_max_tx_fee_percentage', return_value=0)
    def test_run_no_receiving_outputs(self, mock_max_fee, mock_valid_amount, mock_valid_address, mock_utxos):
        """Test run when receiving outputs is empty (all outputs below dust limit)"""
        mock_utxos.return_value = {'utxos': [
            {'value': 100000, 'output_hash': 'hash1', 'output_n': 0, 'confirmations': 6}
        ]}
        mock_valid_address.return_value = True
        mock_valid_amount.return_value = True

        action = SendTransactionAction('test_send_tx')
        action.sending_address = '1TestAddress'
        action.receiving_address = '1RecvAddress'
        action.wallet_type = 'Single'
        action.amount = 0
        action.transaction_type = 'Send2Single'
        action.minimum_output_value = 200000  # Higher than available
        result = action.run()
        assert not result

    @mock.patch('action.sendtransactionaction.get_private_key')
    @mock.patch('action.sendtransactionaction.get_hot_wallet')
    @mock.patch('action.sendtransactionaction.utxos')
    @mock.patch('action.sendtransactionaction.valid_address')
    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.get_max_tx_fee_percentage', return_value=0)
    def test_run_no_private_keys(self, mock_max_fee, mock_valid_amount, mock_valid_address, mock_utxos,
                                  mock_get_hot_wallet, mock_get_priv):
        """Test run when no private keys are found"""
        mock_utxos.return_value = {'utxos': [
            {'value': 100000, 'output_hash': 'hash1', 'output_n': 0, 'confirmations': 6}
        ]}
        mock_valid_address.return_value = True
        mock_valid_amount.return_value = True
        mock_get_hot_wallet.return_value = {}
        mock_get_priv.return_value = {}

        action = SendTransactionAction('test_send_tx')
        action.sending_address = '1TestAddress'
        action.receiving_address = '1RecvAddress'
        action.wallet_type = 'Single'
        action.amount = 0
        action.transaction_type = 'Send2Single'
        result = action.run()
        assert not result

    @mock.patch('action.sendtransactionaction.push_tx')
    @mock.patch('action.sendtransactionaction.txhash', return_value='abc123')
    @mock.patch('action.sendtransactionaction.make_custom_tx', return_value='deadbeef')
    @mock.patch('action.sendtransactionaction.get_high_priority_fee', return_value=10)
    @mock.patch('action.sendtransactionaction.get_private_key')
    @mock.patch('action.sendtransactionaction.get_hot_wallet')
    @mock.patch('action.sendtransactionaction.utxos')
    @mock.patch('action.sendtransactionaction.valid_address')
    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.get_max_tx_fee_percentage', return_value=0)
    def test_run_success_specific_amount(self, mock_max_fee, mock_valid_amount, mock_valid_address, mock_utxos,
                                          mock_get_hot_wallet, mock_get_priv, mock_high_fee, mock_make_tx, mock_txhash, mock_push):
        """Test successful run with specific amount (not send-all)"""
        mock_utxos.return_value = {'utxos': [
            {'value': 100000, 'output_hash': 'hash1', 'output_n': 0, 'confirmations': 6}
        ]}
        mock_valid_address.return_value = True
        mock_valid_amount.return_value = True
        mock_get_hot_wallet.return_value = {'1TestAddress': 'priv_key_1'}
        mock_get_priv.return_value = {'1TestAddress': 'priv_key_1'}
        mock_push.return_value = {'success': True}

        action = SendTransactionAction('test_send_tx')
        action.sending_address = '1TestAddress'
        action.receiving_address = '1RecvAddress'
        action.wallet_type = 'Single'
        action.amount = 50000
        action.transaction_type = 'Send2Single'
        result = action.run()
        assert result

    @mock.patch('action.sendtransactionaction.push_tx')
    @mock.patch('action.sendtransactionaction.txhash', return_value='abc123')
    @mock.patch('action.sendtransactionaction.make_custom_tx', return_value='deadbeef')
    @mock.patch('action.sendtransactionaction.get_high_priority_fee', return_value=10)
    @mock.patch('action.sendtransactionaction.get_private_key')
    @mock.patch('action.sendtransactionaction.get_hot_wallet')
    @mock.patch('action.sendtransactionaction.utxos')
    @mock.patch('action.sendtransactionaction.valid_address')
    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.get_max_tx_fee_percentage', return_value=1)
    def test_run_fee_too_high(self, mock_max_fee, mock_valid_amount, mock_valid_address, mock_utxos,
                               mock_get_hot_wallet, mock_get_priv, mock_high_fee, mock_make_tx, mock_txhash, mock_push):
        """Test run when transaction fee exceeds max percentage"""
        mock_utxos.return_value = {'utxos': [
            {'value': 100000, 'output_hash': 'hash1', 'output_n': 0, 'confirmations': 6}
        ]}
        mock_valid_address.return_value = True
        mock_valid_amount.return_value = True
        mock_get_hot_wallet.return_value = {'1TestAddress': 'priv_key_1'}
        mock_get_priv.return_value = {'1TestAddress': 'priv_key_1'}
        mock_push.return_value = {'success': True}

        action = SendTransactionAction('test_send_tx')
        action.sending_address = '1TestAddress'
        action.receiving_address = '1RecvAddress'
        action.wallet_type = 'Single'
        action.amount = 0
        action.transaction_type = 'Send2Single'
        action.tx_fee_type = 'Fixed'
        action.tx_fee = 10000  # Very high fee
        result = action.run()
        assert not result


class TestConstructTransactionInputs:
    """Tests for construct_transaction_inputs method"""

    def test_construct_transaction_inputs_with_utxos(self):
        from action.sendtransactionaction import TransactionInput
        action = SendTransactionAction('test_send_tx')
        action.sending_address = '1TestAddress'
        action.unspent_outputs = [
            TransactionInput(address='1TestAddress', value=50000, output_hash='hash1', output_n=0, confirmations=6),
            TransactionInput(address='1TestAddress', value=30000, output_hash='hash2', output_n=1, confirmations=3),
        ]
        tx_inputs = action.construct_transaction_inputs()
        assert len(tx_inputs) == 2
        assert tx_inputs[0]['address'] == '1TestAddress'
        assert tx_inputs[0]['value'] == 50000
        assert tx_inputs[0]['output'] == 'hash1:0'
        assert tx_inputs[0]['confirmations'] == 6

    def test_construct_transaction_inputs_empty(self):
        action = SendTransactionAction('test_send_tx')
        action.sending_address = '1TestAddress'
        action.unspent_outputs = []
        tx_inputs = action.construct_transaction_inputs()
        assert tx_inputs == []


class TestGetDistributionSend2LAL:
    """Tests for Send2LAL distribution type"""

    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.valid_address')
    @mock.patch('action.sendtransactionaction.valid_xpub')
    @mock.patch('action.sendtransactionaction.valid_block_height')
    @mock.patch('action.sendtransactionaction.get_lal')
    @mock.patch('action.sendtransactionaction.prime_input_address')
    def test_get_distribution_send2lal(self, mock_prime, mock_get_lal, mock_valid_height, mock_valid_xpub,
                                        mock_valid_address, mock_valid_amount):
        mock_valid_amount.return_value = True
        mock_valid_address.return_value = True
        mock_valid_xpub.return_value = True
        mock_valid_height.return_value = True
        mock_get_lal.return_value = {'LAL': [('prime_addr1', 'linked_addr1')]}
        mock_prime.return_value = {'prime_input_address': 'prime_addr1'}

        from action.sendtransactionaction import TransactionInput
        action = SendTransactionAction('test_send_tx')
        action.sending_address = '1SendAddress'
        action.registration_xpub = 'xpub123'
        action.registration_block_height = 700000
        action.unspent_outputs = [
            TransactionInput(address='1SendAddress', value=50000, output_hash='hash1', output_n=0, confirmations=6),
        ]
        distribution = action.get_distribution('Send2LAL', 50000)
        assert distribution == {'linked_addr1': 50000}

    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.valid_address')
    @mock.patch('action.sendtransactionaction.valid_xpub')
    @mock.patch('action.sendtransactionaction.valid_block_height')
    @mock.patch('action.sendtransactionaction.get_lal')
    @mock.patch('action.sendtransactionaction.prime_input_address')
    def test_get_distribution_send2lal_no_linked(self, mock_prime, mock_get_lal, mock_valid_height, mock_valid_xpub,
                                                  mock_valid_address, mock_valid_amount):
        mock_valid_amount.return_value = True
        mock_valid_address.return_value = True
        mock_valid_xpub.return_value = True
        mock_valid_height.return_value = True
        mock_get_lal.return_value = {'LAL': [('other_addr', 'linked_addr')]}
        mock_prime.return_value = {'prime_input_address': 'prime_addr1'}

        from action.sendtransactionaction import TransactionInput
        action = SendTransactionAction('test_send_tx')
        action.sending_address = '1SendAddress'
        action.registration_xpub = 'xpub123'
        action.registration_block_height = 700000
        action.unspent_outputs = [
            TransactionInput(address='1SendAddress', value=50000, output_hash='hash1', output_n=0, confirmations=6),
        ]
        with pytest.raises(Exception) as exc_info:
            action.get_distribution('Send2LAL', 50000)
        assert 'linked addresses' in str(exc_info.value)

    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.valid_address')
    @mock.patch('action.sendtransactionaction.valid_xpub')
    @mock.patch('action.sendtransactionaction.valid_block_height')
    @mock.patch('action.sendtransactionaction.get_lal')
    @mock.patch('action.sendtransactionaction.prime_input_address')
    def test_get_distribution_send2lal_duplicate_linked_address_accumulates(
            self, mock_prime, mock_get_lal, mock_valid_height, mock_valid_xpub,
            mock_valid_address, mock_valid_amount):
        """Two utxos mapping to the same linked address must be summed, not silently overwritten."""
        mock_valid_amount.return_value = True
        mock_valid_address.return_value = True
        mock_valid_xpub.return_value = True
        mock_valid_height.return_value = True
        mock_get_lal.return_value = {'LAL': [('prime_addr', 'shared_linked_addr')]}
        mock_prime.return_value = {'prime_input_address': 'prime_addr'}

        from action.sendtransactionaction import TransactionInput
        action = SendTransactionAction('test_send_tx')
        action.sending_address = '1SendAddress'
        action.registration_xpub = 'xpub123'
        action.registration_block_height = 700000
        action.unspent_outputs = [
            TransactionInput(address='1SendAddress', value=30000, output_hash='hash1', output_n=0, confirmations=6),
            TransactionInput(address='1SendAddress', value=20000, output_hash='hash2', output_n=1, confirmations=6),
        ]

        distribution = action.get_distribution('Send2LAL', 50000)

        # Both utxos map to the same linked address; their values must be summed (not overwritten).
        assert distribution == {'shared_linked_addr': 50000}

    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.valid_address')
    @mock.patch('action.sendtransactionaction.valid_xpub')
    @mock.patch('action.sendtransactionaction.valid_block_height')
    @mock.patch('action.sendtransactionaction.get_lal')
    def test_get_distribution_send2lal_invalid_data(self, mock_get_lal, mock_valid_height, mock_valid_xpub,
                                                     mock_valid_address, mock_valid_amount):
        mock_valid_amount.return_value = True
        mock_valid_address.return_value = True
        mock_valid_xpub.return_value = True
        mock_valid_height.return_value = True
        mock_get_lal.return_value = {'error': 'LAL not found'}

        action = SendTransactionAction('test_send_tx')
        action.sending_address = '1SendAddress'
        action.registration_xpub = 'xpub123'
        action.registration_block_height = 700000
        with pytest.raises(Exception) as exc_info:
            action.get_distribution('Send2LAL', 50000)
        assert 'invalid LAL' in str(exc_info.value)


class TestGetReceivingOutputsRemaining:
    """Tests for get_receiving_outputs with remaining amount handling"""

    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.valid_distribution')
    def test_get_receiving_outputs_remaining_amount(self, mock_valid_distribution, mock_valid_amount):
        """Test that remaining amount goes to first output"""
        mock_valid_amount.return_value = True
        mock_valid_distribution.return_value = True

        action = SendTransactionAction('test_send_tx')
        action.distribution = {'addr1': 50, 'addr2': 50}
        action.transaction_type = 'Send2Many'
        action.minimum_output_value = 10

        outputs = action.get_receiving_outputs(101)  # Odd number to force rounding
        total = sum(o.value for o in outputs)
        assert total == 101

    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.valid_distribution')
    def test_get_receiving_outputs_excluded_low_share_not_inflated(self, mock_valid_distribution, mock_valid_amount):
        """Regression: excluding a below-minimum recipient must not inflate the remaining outputs."""
        mock_valid_amount.return_value = True
        mock_valid_distribution.return_value = True

        action = SendTransactionAction('test_send_tx')
        action.distribution = {'addr_large': 9898, 'addr_high': 102, 'addr_low': 100}
        action.transaction_type = 'Send2Many'
        action.minimum_output_value = 10_000

        outputs = action.get_receiving_outputs(1_000_000)

        assert sum(o.value for o in outputs) == 1_000_000
        by_address = {o.address: o.value for o in outputs}
        assert by_address['addr_high'] == 10099

    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.valid_distribution')
    def test_get_receiving_outputs_remaining_absorbed_by_first_output(self, mock_valid_distribution, mock_valid_amount):
        """Regression test: the rounding remainder is absorbed into the FIRST output.

        The old implementation iterated the sorted distribution backwards (lowest
        share first) and would have put the 2-satoshi remainder on the lowest-share
        output instead of the first one.
        """
        mock_valid_amount.return_value = True
        mock_valid_distribution.return_value = True

        action = SendTransactionAction('test_send_tx')
        action.distribution = {'addr_a': 40, 'addr_b': 35, 'addr_c': 25}
        action.transaction_type = 'Send2Many'
        action.minimum_output_value = 10

        outputs = action.get_receiving_outputs(997)

        by_address = {o.address: o.value for o in outputs}
        # addr_a absorbs the 2-satoshi rounding remainder (398 + 2 = 400)
        assert by_address == {'addr_a': 400, 'addr_b': 348, 'addr_c': 249}
        assert sum(o.value for o in outputs) == 997

    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.valid_distribution')
    def test_get_receiving_outputs_aborts_when_remainder_not_dust(self, mock_valid_distribution, mock_valid_amount):
        """The distribution is aborted (empty list) when the remainder is not smaller than the minimum output value."""
        mock_valid_amount.return_value = True
        mock_valid_distribution.return_value = True

        action = SendTransactionAction('test_send_tx')
        action.distribution = {'addr_big': 90, 'addr_small1': 5, 'addr_small2': 5}
        action.transaction_type = 'Send2Many'
        action.minimum_output_value = 100

        # addr_big gets 90% of 1000 = 900 (kept); the two 5% recipients get 50 each (< 100, excluded).
        # The 100 satoshis of excluded value accumulate as the remainder, which is not smaller than the
        # minimum output value, so the distribution cannot be honoured without re-allocating funds.
        outputs = action.get_receiving_outputs(1000)

        assert outputs == []

    def test_get_receiving_outputs_negative_remainder_subtracted(self):
        """A negative remainder (defensive path) is subtracted from the first output when it stays >= minimum."""
        from action.sendtransactionaction import TransactionOutput

        action = SendTransactionAction('test_send_tx')
        action.minimum_output_value = 100

        receiving_outputs = [TransactionOutput('addr1', 1000)]
        outputs = action._finalize_receiving_outputs(receiving_outputs, -5)

        assert len(outputs) == 1
        assert outputs[0].value == 995

    def test_get_receiving_outputs_negative_remainder_cannot_correct(self):
        """A negative remainder aborts when subtracting it would drop the first output below the minimum."""
        from action.sendtransactionaction import TransactionOutput

        action = SendTransactionAction('test_send_tx')
        action.minimum_output_value = 100

        receiving_outputs = [TransactionOutput('addr1', 100)]
        outputs = action._finalize_receiving_outputs(receiving_outputs, -1)

        assert outputs == []

    def test_finalize_receiving_outputs_invariant_violation_returns_empty(self):
        """A first output below the minimum output value violates the invariant and returns an empty list."""
        from action.sendtransactionaction import TransactionOutput

        action = SendTransactionAction('test_send_tx')
        action.minimum_output_value = 100

        outputs = action._finalize_receiving_outputs([TransactionOutput('addr1', 50)], 0)

        assert outputs == []


class TestConfigureChangeAddress:
    """Tests for change_address configuration"""

    @mock.patch('action.sendtransactionaction.valid_address')
    def test_configure_change_address(self, mock_valid_address):
        mock_valid_address.return_value = True
        action = SendTransactionAction('test_send_tx')
        action.configure(change_address='1ChangeAddress')
        assert action.change_address == '1ChangeAddress'
        assert action.receiving_address is None

    @mock.patch('action.sendtransactionaction.valid_address')
    def test_configure_change_address_and_receiving_address(self, mock_valid_address):
        mock_valid_address.return_value = True
        action = SendTransactionAction('test_send_tx')
        action.configure(change_address='1ChangeAddress', receiving_address='1ReceivingAddress')
        assert action.change_address == '1ChangeAddress'
        assert action.receiving_address == '1ReceivingAddress'


class TestFixedFeeInvalid:
    """Tests for invalid fixed fee"""

    @mock.patch('action.sendtransactionaction.get_private_key')
    @mock.patch('action.sendtransactionaction.get_hot_wallet')
    @mock.patch('action.sendtransactionaction.utxos')
    @mock.patch('action.sendtransactionaction.valid_address')
    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.make_custom_tx', return_value='deadbeef')
    @mock.patch('action.sendtransactionaction.get_max_tx_fee_percentage', return_value=0)
    def test_run_fixed_fee_invalid_type(self, mock_max_fee, mock_make_tx, mock_valid_amount, mock_valid_address,
                                         mock_utxos, mock_get_hot_wallet, mock_get_priv):
        """Test run with Fixed fee type but non-int tx_fee raises exception"""
        mock_utxos.return_value = {'utxos': [
            {'value': 100000, 'output_hash': 'hash1', 'output_n': 0, 'confirmations': 6}
        ]}
        mock_valid_address.return_value = True
        mock_valid_amount.return_value = True
        mock_get_hot_wallet.return_value = {'1TestAddress': 'priv_key_1'}
        mock_get_priv.return_value = {'1TestAddress': 'priv_key_1'}

        action = SendTransactionAction('test_send_tx')
        action.sending_address = '1TestAddress'
        action.receiving_address = '1RecvAddress'
        action.wallet_type = 'Single'
        action.amount = 0
        action.transaction_type = 'Send2Single'
        action.tx_fee_type = 'Fixed'
        action.tx_fee = 'not_an_int'
        with pytest.raises(Exception) as exc_info:
            action.run()
        assert 'Invalid fixed transaction fee' in str(exc_info.value)


class TestGetDistributionValidationErrors:
    """Tests for get_distribution validation error paths"""

    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.valid_address')
    @mock.patch('action.sendtransactionaction.valid_block_height')
    def test_send2sil_invalid_registration_address(self, mock_valid_height, mock_valid_address, mock_valid_amount):
        mock_valid_amount.return_value = True
        mock_valid_address.return_value = False
        mock_valid_height.return_value = True
        action = SendTransactionAction('test_send_tx')
        action.registration_address = 'invalid'
        action.registration_block_height = 700000
        with pytest.raises(Exception) as exc_info:
            action.get_distribution('Send2SIL', 50000)
        assert 'invalid registration_address' in str(exc_info.value)

    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.valid_address')
    @mock.patch('action.sendtransactionaction.valid_block_height')
    def test_send2sil_invalid_block_height(self, mock_valid_height, mock_valid_address, mock_valid_amount):
        mock_valid_amount.return_value = True
        mock_valid_address.return_value = True
        mock_valid_height.return_value = False
        action = SendTransactionAction('test_send_tx')
        action.registration_address = '1RegAddress'
        action.registration_block_height = 'invalid'
        with pytest.raises(Exception) as exc_info:
            action.get_distribution('Send2SIL', 50000)
        assert 'invalid registration_block_height' in str(exc_info.value)

    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.valid_address')
    @mock.patch('action.sendtransactionaction.valid_xpub')
    @mock.patch('action.sendtransactionaction.valid_block_height')
    def test_send2lbl_invalid_registration_address(self, mock_valid_height, mock_valid_xpub, mock_valid_address, mock_valid_amount):
        mock_valid_amount.return_value = True
        mock_valid_address.return_value = False
        mock_valid_xpub.return_value = True
        mock_valid_height.return_value = True
        action = SendTransactionAction('test_send_tx')
        action.registration_address = 'invalid'
        action.registration_xpub = 'xpub123'
        action.registration_block_height = 700000
        with pytest.raises(Exception) as exc_info:
            action.get_distribution('Send2LBL', 50000)
        assert 'invalid registration_address' in str(exc_info.value)

    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.valid_address')
    @mock.patch('action.sendtransactionaction.valid_xpub')
    @mock.patch('action.sendtransactionaction.valid_block_height')
    def test_send2lbl_invalid_xpub(self, mock_valid_height, mock_valid_xpub, mock_valid_address, mock_valid_amount):
        mock_valid_amount.return_value = True
        mock_valid_address.return_value = True
        mock_valid_xpub.return_value = False
        mock_valid_height.return_value = True
        action = SendTransactionAction('test_send_tx')
        action.registration_address = '1RegAddress'
        action.registration_xpub = 'invalid'
        action.registration_block_height = 700000
        with pytest.raises(Exception) as exc_info:
            action.get_distribution('Send2LBL', 50000)
        assert 'invalid registration_xpub' in str(exc_info.value)

    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.valid_address')
    @mock.patch('action.sendtransactionaction.valid_xpub')
    @mock.patch('action.sendtransactionaction.valid_block_height')
    def test_send2lbl_invalid_block_height(self, mock_valid_height, mock_valid_xpub, mock_valid_address, mock_valid_amount):
        mock_valid_amount.return_value = True
        mock_valid_address.return_value = True
        mock_valid_xpub.return_value = True
        mock_valid_height.return_value = False
        action = SendTransactionAction('test_send_tx')
        action.registration_address = '1RegAddress'
        action.registration_xpub = 'xpub123'
        action.registration_block_height = 'invalid'
        with pytest.raises(Exception) as exc_info:
            action.get_distribution('Send2LBL', 50000)
        assert 'invalid registration_block_height' in str(exc_info.value)

    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.valid_address')
    @mock.patch('action.sendtransactionaction.valid_xpub')
    @mock.patch('action.sendtransactionaction.valid_block_height')
    @mock.patch('action.sendtransactionaction.get_lbl')
    def test_send2lbl_invalid_lbl_data(self, mock_get_lbl, mock_valid_height, mock_valid_xpub, mock_valid_address, mock_valid_amount):
        mock_valid_amount.return_value = True
        mock_valid_address.return_value = True
        mock_valid_xpub.return_value = True
        mock_valid_height.return_value = True
        mock_get_lbl.return_value = {'error': 'LBL not found'}
        action = SendTransactionAction('test_send_tx')
        action.registration_address = '1RegAddress'
        action.registration_xpub = 'xpub123'
        action.registration_block_height = 700000
        with pytest.raises(Exception) as exc_info:
            action.get_distribution('Send2LBL', 50000)
        assert 'invalid LBL' in str(exc_info.value)

    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.valid_address')
    @mock.patch('action.sendtransactionaction.valid_xpub')
    @mock.patch('action.sendtransactionaction.valid_block_height')
    def test_send2lrl_invalid_registration_address(self, mock_valid_height, mock_valid_xpub, mock_valid_address, mock_valid_amount):
        mock_valid_amount.return_value = True
        mock_valid_address.return_value = False
        mock_valid_xpub.return_value = True
        mock_valid_height.return_value = True
        action = SendTransactionAction('test_send_tx')
        action.registration_address = 'invalid'
        action.registration_xpub = 'xpub123'
        action.registration_block_height = 700000
        with pytest.raises(Exception) as exc_info:
            action.get_distribution('Send2LRL', 50000)
        assert 'invalid registration_address' in str(exc_info.value)

    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.valid_address')
    @mock.patch('action.sendtransactionaction.valid_xpub')
    @mock.patch('action.sendtransactionaction.valid_block_height')
    def test_send2lrl_invalid_xpub(self, mock_valid_height, mock_valid_xpub, mock_valid_address, mock_valid_amount):
        mock_valid_amount.return_value = True
        mock_valid_address.return_value = True
        mock_valid_xpub.return_value = False
        mock_valid_height.return_value = True
        action = SendTransactionAction('test_send_tx')
        action.registration_address = '1RegAddress'
        action.registration_xpub = 'invalid'
        action.registration_block_height = 700000
        with pytest.raises(Exception) as exc_info:
            action.get_distribution('Send2LRL', 50000)
        assert 'invalid registration_xpub' in str(exc_info.value)

    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.valid_address')
    @mock.patch('action.sendtransactionaction.valid_xpub')
    @mock.patch('action.sendtransactionaction.valid_block_height')
    def test_send2lrl_invalid_block_height(self, mock_valid_height, mock_valid_xpub, mock_valid_address, mock_valid_amount):
        mock_valid_amount.return_value = True
        mock_valid_address.return_value = True
        mock_valid_xpub.return_value = True
        mock_valid_height.return_value = False
        action = SendTransactionAction('test_send_tx')
        action.registration_address = '1RegAddress'
        action.registration_xpub = 'xpub123'
        action.registration_block_height = 'invalid'
        with pytest.raises(Exception) as exc_info:
            action.get_distribution('Send2LRL', 50000)
        assert 'invalid registration_block_height' in str(exc_info.value)

    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.valid_address')
    @mock.patch('action.sendtransactionaction.valid_xpub')
    @mock.patch('action.sendtransactionaction.valid_block_height')
    @mock.patch('action.sendtransactionaction.get_lrl')
    def test_send2lrl_invalid_lrl_data(self, mock_get_lrl, mock_valid_height, mock_valid_xpub, mock_valid_address, mock_valid_amount):
        mock_valid_amount.return_value = True
        mock_valid_address.return_value = True
        mock_valid_xpub.return_value = True
        mock_valid_height.return_value = True
        mock_get_lrl.return_value = {'error': 'LRL not found'}
        action = SendTransactionAction('test_send_tx')
        action.registration_address = '1RegAddress'
        action.registration_xpub = 'xpub123'
        action.registration_block_height = 700000
        with pytest.raises(Exception) as exc_info:
            action.get_distribution('Send2LRL', 50000)
        assert 'invalid LRL' in str(exc_info.value)

    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.valid_address')
    @mock.patch('action.sendtransactionaction.valid_xpub')
    @mock.patch('action.sendtransactionaction.valid_block_height')
    def test_send2lsl_invalid_registration_address(self, mock_valid_height, mock_valid_xpub, mock_valid_address, mock_valid_amount):
        mock_valid_amount.return_value = True
        mock_valid_address.return_value = False
        mock_valid_xpub.return_value = True
        mock_valid_height.return_value = True
        action = SendTransactionAction('test_send_tx')
        action.registration_address = 'invalid'
        action.registration_xpub = 'xpub123'
        action.registration_block_height = 700000
        with pytest.raises(Exception) as exc_info:
            action.get_distribution('Send2LSL', 50000)
        assert 'invalid registration_address' in str(exc_info.value)

    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.valid_address')
    @mock.patch('action.sendtransactionaction.valid_xpub')
    @mock.patch('action.sendtransactionaction.valid_block_height')
    def test_send2lsl_invalid_xpub(self, mock_valid_height, mock_valid_xpub, mock_valid_address, mock_valid_amount):
        mock_valid_amount.return_value = True
        mock_valid_address.return_value = True
        mock_valid_xpub.return_value = False
        mock_valid_height.return_value = True
        action = SendTransactionAction('test_send_tx')
        action.registration_address = '1RegAddress'
        action.registration_xpub = 'invalid'
        action.registration_block_height = 700000
        with pytest.raises(Exception) as exc_info:
            action.get_distribution('Send2LSL', 50000)
        assert 'invalid registration_xpub' in str(exc_info.value)

    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.valid_address')
    @mock.patch('action.sendtransactionaction.valid_xpub')
    @mock.patch('action.sendtransactionaction.valid_block_height')
    def test_send2lsl_invalid_block_height(self, mock_valid_height, mock_valid_xpub, mock_valid_address, mock_valid_amount):
        mock_valid_amount.return_value = True
        mock_valid_address.return_value = True
        mock_valid_xpub.return_value = True
        mock_valid_height.return_value = False
        action = SendTransactionAction('test_send_tx')
        action.registration_address = '1RegAddress'
        action.registration_xpub = 'xpub123'
        action.registration_block_height = 'invalid'
        with pytest.raises(Exception) as exc_info:
            action.get_distribution('Send2LSL', 50000)
        assert 'invalid registration_block_height' in str(exc_info.value)

    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.valid_address')
    @mock.patch('action.sendtransactionaction.valid_xpub')
    @mock.patch('action.sendtransactionaction.valid_block_height')
    @mock.patch('action.sendtransactionaction.get_lsl')
    def test_send2lsl_invalid_lsl_data(self, mock_get_lsl, mock_valid_height, mock_valid_xpub, mock_valid_address, mock_valid_amount):
        mock_valid_amount.return_value = True
        mock_valid_address.return_value = True
        mock_valid_xpub.return_value = True
        mock_valid_height.return_value = True
        mock_get_lsl.return_value = {'error': 'LSL not found'}
        action = SendTransactionAction('test_send_tx')
        action.registration_address = '1RegAddress'
        action.registration_xpub = 'xpub123'
        action.registration_block_height = 700000
        with pytest.raises(Exception) as exc_info:
            action.get_distribution('Send2LSL', 50000)
        assert 'invalid LSL' in str(exc_info.value)

    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.valid_address')
    @mock.patch('action.sendtransactionaction.valid_xpub')
    @mock.patch('action.sendtransactionaction.valid_block_height')
    def test_send2lal_invalid_sending_address(self, mock_valid_height, mock_valid_xpub, mock_valid_address, mock_valid_amount):
        mock_valid_amount.return_value = True
        mock_valid_address.return_value = False
        mock_valid_xpub.return_value = True
        mock_valid_height.return_value = True
        action = SendTransactionAction('test_send_tx')
        action.sending_address = 'invalid'
        action.registration_xpub = 'xpub123'
        action.registration_block_height = 700000
        with pytest.raises(Exception) as exc_info:
            action.get_distribution('Send2LAL', 50000)
        assert 'invalid sending_address' in str(exc_info.value)

    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.valid_address')
    @mock.patch('action.sendtransactionaction.valid_xpub')
    @mock.patch('action.sendtransactionaction.valid_block_height')
    def test_send2lal_invalid_xpub(self, mock_valid_height, mock_valid_xpub, mock_valid_address, mock_valid_amount):
        mock_valid_amount.return_value = True
        mock_valid_address.return_value = True
        mock_valid_xpub.return_value = False
        mock_valid_height.return_value = True
        action = SendTransactionAction('test_send_tx')
        action.sending_address = '1SendAddress'
        action.registration_xpub = 'invalid'
        action.registration_block_height = 700000
        with pytest.raises(Exception) as exc_info:
            action.get_distribution('Send2LAL', 50000)
        assert 'invalid registration_xpub' in str(exc_info.value)

    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.valid_address')
    @mock.patch('action.sendtransactionaction.valid_xpub')
    @mock.patch('action.sendtransactionaction.valid_block_height')
    def test_send2lal_invalid_block_height(self, mock_valid_height, mock_valid_xpub, mock_valid_address, mock_valid_amount):
        mock_valid_amount.return_value = True
        mock_valid_address.return_value = True
        mock_valid_xpub.return_value = True
        mock_valid_height.return_value = False
        action = SendTransactionAction('test_send_tx')
        action.sending_address = '1SendAddress'
        action.registration_xpub = 'xpub123'
        action.registration_block_height = 'invalid'
        with pytest.raises(Exception) as exc_info:
            action.get_distribution('Send2LAL', 50000)
        assert 'invalid registration_block_height' in str(exc_info.value)


class TestRunEdgeCases:
    """Tests for run() method edge cases covering remaining uncovered lines"""

    @mock.patch('action.sendtransactionaction.push_tx')
    @mock.patch('action.sendtransactionaction.txhash', return_value='abc123')
    @mock.patch('action.sendtransactionaction.make_custom_tx', return_value='deadbeef')
    @mock.patch('action.sendtransactionaction.get_high_priority_fee', return_value=10)
    @mock.patch('action.sendtransactionaction.get_private_key')
    @mock.patch('action.sendtransactionaction.get_hot_wallet')
    @mock.patch('action.sendtransactionaction.utxos')
    @mock.patch('action.sendtransactionaction.valid_address')
    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.get_max_tx_fee_percentage', return_value=0)
    def test_run_with_spellbook_fee_output(self, mock_max_fee, mock_valid_amount, mock_valid_address, mock_utxos,
                                            mock_get_hot_wallet, mock_get_priv, mock_high_fee, mock_make_tx, mock_txhash, mock_push):
        """Test run with fee_address and spellbook_fee > 0 creating a fee output"""
        mock_utxos.return_value = {'utxos': [
            {'value': 100000, 'output_hash': 'hash1', 'output_n': 0, 'confirmations': 6}
        ]}
        mock_valid_address.return_value = True
        mock_valid_amount.return_value = True
        mock_get_hot_wallet.return_value = {'1TestAddress': 'priv_key_1'}
        mock_get_priv.return_value = {'1TestAddress': 'priv_key_1'}
        mock_push.return_value = {'success': True}

        action = SendTransactionAction('test_send_tx')
        action.sending_address = '1TestAddress'
        action.receiving_address = '1RecvAddress'
        action.wallet_type = 'Single'
        action.amount = 0
        action.transaction_type = 'Send2Single'
        action.fee_address = '1FeeAddress'
        action.fee_percentage = 5
        result = action.run()
        assert result

    @mock.patch('action.sendtransactionaction.get_private_key')
    @mock.patch('action.sendtransactionaction.get_hot_wallet')
    @mock.patch('action.sendtransactionaction.utxos')
    @mock.patch('action.sendtransactionaction.valid_address')
    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.make_custom_tx', return_value='deadbeef')
    @mock.patch('action.sendtransactionaction.get_max_tx_fee_percentage', return_value=0)
    def test_run_unknown_tx_fee_type(self, mock_max_fee, mock_make_tx, mock_valid_amount, mock_valid_address,
                                      mock_utxos, mock_get_hot_wallet, mock_get_priv):
        """Test run with unknown tx_fee_type raises NotImplementedError"""
        mock_utxos.return_value = {'utxos': [
            {'value': 100000, 'output_hash': 'hash1', 'output_n': 0, 'confirmations': 6}
        ]}
        mock_valid_address.return_value = True
        mock_valid_amount.return_value = True
        mock_get_hot_wallet.return_value = {'1TestAddress': 'priv_key_1'}
        mock_get_priv.return_value = {'1TestAddress': 'priv_key_1'}

        action = SendTransactionAction('test_send_tx')
        action.sending_address = '1TestAddress'
        action.receiving_address = '1RecvAddress'
        action.wallet_type = 'Single'
        action.amount = 0
        action.transaction_type = 'Send2Single'
        action.tx_fee_type = 'Unknown'
        with pytest.raises(NotImplementedError) as exc_info:
            action.run()
        assert 'Unknown transaction fee type' in str(exc_info.value)

    @mock.patch('action.sendtransactionaction.make_custom_tx', return_value='deadbeef')
    @mock.patch('action.sendtransactionaction.get_high_priority_fee', return_value=100000)
    @mock.patch('action.sendtransactionaction.get_private_key')
    @mock.patch('action.sendtransactionaction.get_hot_wallet')
    @mock.patch('action.sendtransactionaction.utxos')
    @mock.patch('action.sendtransactionaction.valid_address')
    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.get_max_tx_fee_percentage', return_value=0)
    def test_run_send_all_fee_exceeds_value(self, mock_max_fee, mock_valid_amount, mock_valid_address, mock_utxos,
                                             mock_get_hot_wallet, mock_get_priv, mock_high_fee, mock_make_tx):
        """Test run send-all where total sending value is less than transaction fee"""
        mock_utxos.return_value = {'utxos': [
            {'value': 100000, 'output_hash': 'hash1', 'output_n': 0, 'confirmations': 6}
        ]}
        mock_valid_address.return_value = True
        mock_valid_amount.return_value = True
        mock_get_hot_wallet.return_value = {'1TestAddress': 'priv_key_1'}
        mock_get_priv.return_value = {'1TestAddress': 'priv_key_1'}

        action = SendTransactionAction('test_send_tx')
        action.sending_address = '1TestAddress'
        action.receiving_address = '1RecvAddress'
        action.wallet_type = 'Single'
        action.amount = 0
        action.transaction_type = 'Send2Single'
        # transaction_size = len('deadbeef')/2 = 4, fee = 4 * 100000 = 400000 > 100000
        result = action.run()
        assert not result

    @mock.patch('action.sendtransactionaction.make_custom_tx', return_value='deadbeef')
    @mock.patch('action.sendtransactionaction.get_high_priority_fee', return_value=10)
    @mock.patch('action.sendtransactionaction.get_private_key')
    @mock.patch('action.sendtransactionaction.get_hot_wallet')
    @mock.patch('action.sendtransactionaction.utxos')
    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.valid_distribution')
    @mock.patch('action.sendtransactionaction.get_max_tx_fee_percentage', return_value=0)
    def test_run_send_all_output_cannot_cover_fee_share(self, mock_max_fee, mock_valid_dist, mock_valid_amount,
                                                          mock_utxos, mock_get_hot_wallet, mock_get_priv,
                                                          mock_high_fee, mock_make_tx):
        """Test run send-all with Send2Many where one output can't cover its fee share"""
        mock_utxos.return_value = {'utxos': [
            {'value': 100000, 'output_hash': 'hash1', 'output_n': 0, 'confirmations': 6}
        ]}
        mock_valid_amount.return_value = True
        mock_valid_dist.return_value = True
        mock_get_hot_wallet.return_value = {'1TestAddress': 'priv_key_1'}
        mock_get_priv.return_value = {'1TestAddress': 'priv_key_1'}

        action = SendTransactionAction('test_send_tx')
        action.sending_address = '1TestAddress'
        action.wallet_type = 'Single'
        action.amount = 0
        action.transaction_type = 'Send2Many'
        action.distribution = {'addr1': 99, 'addr2': 1}
        action.minimum_output_value = 1
        # addr2 gets 1% of 100000 = 1000, fee_share = 4*10/2 = 20, 1000 > 20 so this passes
        # But let's make fee higher: fee = 4 * 100000 = 400000, fee_share = 200000
        # addr2 = 1000 < 200000 -> should fail
        mock_high_fee.return_value = 100000
        result = action.run()
        assert not result

    @mock.patch('action.sendtransactionaction.make_custom_tx', return_value='deadbeef')
    @mock.patch('action.sendtransactionaction.get_high_priority_fee', return_value=10)
    @mock.patch('action.sendtransactionaction.get_private_key')
    @mock.patch('action.sendtransactionaction.get_hot_wallet')
    @mock.patch('action.sendtransactionaction.utxos')
    @mock.patch('action.sendtransactionaction.valid_address')
    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.get_max_tx_fee_percentage', return_value=0)
    def test_run_change_cannot_cover_fee(self, mock_max_fee, mock_valid_amount, mock_valid_address, mock_utxos,
                                          mock_get_hot_wallet, mock_get_priv, mock_high_fee, mock_make_tx):
        """Test run with specific amount where change output can't cover transaction fee"""
        mock_utxos.return_value = {'utxos': [
            {'value': 100000, 'output_hash': 'hash1', 'output_n': 0, 'confirmations': 6}
        ]}
        mock_valid_address.return_value = True
        mock_valid_amount.return_value = True
        mock_get_hot_wallet.return_value = {'1TestAddress': 'priv_key_1'}
        mock_get_priv.return_value = {'1TestAddress': 'priv_key_1'}

        action = SendTransactionAction('test_send_tx')
        action.sending_address = '1TestAddress'
        action.receiving_address = '1RecvAddress'
        action.wallet_type = 'Single'
        action.amount = 99990
        action.transaction_type = 'Send2Single'
        # change = 100000 - 99990 - 0 = 10, fee = 4 * 10 = 40, 10 < 40 -> fail
        result = action.run()
        assert not result

    @mock.patch('action.sendtransactionaction.make_custom_tx', return_value='deadbeef')
    @mock.patch('action.sendtransactionaction.get_high_priority_fee', return_value=1000)
    @mock.patch('action.sendtransactionaction.get_private_key')
    @mock.patch('action.sendtransactionaction.get_hot_wallet')
    @mock.patch('action.sendtransactionaction.utxos')
    @mock.patch('action.sendtransactionaction.valid_distribution')
    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.get_max_tx_fee_percentage', return_value=0)
    def test_run_send_all_one_output_cannot_cover_fee_share(self, mock_max_fee, mock_valid_amount,
                                                          mock_valid_dist, mock_utxos, mock_get_hot_wallet, mock_get_priv,
                                                          mock_high_fee, mock_make_tx):
        """Test run send-all where total >= fee but one output < fee_share (line 301-302)"""
        mock_utxos.return_value = {'utxos': [
            {'value': 100000, 'output_hash': 'hash1', 'output_n': 0, 'confirmations': 6}
        ]}
        mock_valid_amount.return_value = True
        mock_valid_dist.return_value = True
        mock_get_hot_wallet.return_value = {'1TestAddress': 'priv_key_1'}
        mock_get_priv.return_value = {'1TestAddress': 'priv_key_1'}

        action = SendTransactionAction('test_send_tx')
        action.sending_address = '1TestAddress'
        action.wallet_type = 'Single'
        action.amount = 0
        action.transaction_type = 'Send2Many'
        action.distribution = {'addr1': 99, 'addr2': 1}
        action.minimum_output_value = 1
        # sending_amount = 100000, addr1=99000, addr2=1000
        # tx_size=4 bytes, fee=4*1000=4000, total=100000 >= 4000 (passes line 294)
        # fee_share=4000/2=2000, addr2=1000 < 2000 -> hits line 301-302
        result = action.run()
        assert not result

    @mock.patch('action.sendtransactionaction.push_tx')
    @mock.patch('action.sendtransactionaction.txhash', return_value='abc123')
    @mock.patch('action.sendtransactionaction.make_custom_tx', side_effect=['deadbeef', None])
    @mock.patch('action.sendtransactionaction.get_high_priority_fee', return_value=10)
    @mock.patch('action.sendtransactionaction.get_private_key')
    @mock.patch('action.sendtransactionaction.get_hot_wallet')
    @mock.patch('action.sendtransactionaction.utxos')
    @mock.patch('action.sendtransactionaction.valid_address')
    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.get_max_tx_fee_percentage', return_value=0)
    def test_run_second_make_custom_tx_returns_none(self, mock_max_fee, mock_valid_amount, mock_valid_address, mock_utxos,
                                                     mock_get_hot_wallet, mock_get_priv, mock_high_fee, mock_make_tx,
                                                     mock_txhash, mock_push):
        """Test run when second make_custom_tx returns None"""
        mock_utxos.return_value = {'utxos': [
            {'value': 100000, 'output_hash': 'hash1', 'output_n': 0, 'confirmations': 6}
        ]}
        mock_valid_address.return_value = True
        mock_valid_amount.return_value = True
        mock_get_hot_wallet.return_value = {'1TestAddress': 'priv_key_1'}
        mock_get_priv.return_value = {'1TestAddress': 'priv_key_1'}

        action = SendTransactionAction('test_send_tx')
        action.sending_address = '1TestAddress'
        action.receiving_address = '1RecvAddress'
        action.wallet_type = 'Single'
        action.amount = 0
        action.transaction_type = 'Send2Single'
        result = action.run()
        assert not result


class TestRunSendAllFeeSplitRemainder:
    """Tests for the send-all fee split that distributes the fee exactly across outputs."""

    @mock.patch('action.sendtransactionaction.push_tx')
    @mock.patch('action.sendtransactionaction.txhash', return_value='abc123')
    @mock.patch('action.sendtransactionaction.make_custom_tx', return_value='abcdef')
    @mock.patch('action.sendtransactionaction.get_high_priority_fee', return_value=3)
    @mock.patch('action.sendtransactionaction.get_private_key')
    @mock.patch('action.sendtransactionaction.get_hot_wallet')
    @mock.patch('action.sendtransactionaction.utxos')
    @mock.patch('action.sendtransactionaction.valid_distribution')
    @mock.patch('action.sendtransactionaction.valid_amount')
    @mock.patch('action.sendtransactionaction.get_max_tx_fee_percentage', return_value=0)
    def test_run_send_all_fee_split_no_dropped_satoshis(self, mock_max_fee, mock_valid_amount, mock_valid_dist,
                                                         mock_utxos, mock_get_hot_wallet, mock_get_priv,
                                                         mock_high_fee, mock_make_tx, mock_txhash, mock_push):
        """The send-all fee split distributes the full fee, dropping no satoshis on an uneven split."""
        mock_utxos.return_value = {'utxos': [
            {'value': 1000, 'output_hash': 'hash1', 'output_n': 0, 'confirmations': 6}
        ]}
        mock_valid_amount.return_value = True
        mock_valid_dist.return_value = True
        mock_get_hot_wallet.return_value = {'1TestAddress': 'priv_key_1'}
        mock_get_priv.return_value = {'1TestAddress': 'priv_key_1'}
        mock_push.return_value = {'success': True}

        action = SendTransactionAction('test_send_tx')
        action.sending_address = '1TestAddress'
        action.wallet_type = 'Single'
        action.amount = 0
        action.transaction_type = 'Send2Many'
        action.distribution = {'addr1': 50, 'addr2': 50}
        action.minimum_output_value = 1

        result = action.run()
        assert result

        # transaction = 'abcdef' (6 hex chars = 3 bytes), fee = 3 * 3 = 9 satoshis
        # fee_share = 9 // 2 = 4, remainder = 1 -> the highest-value output loses an extra satoshi
        second_call_outputs = mock_make_tx.call_args_list[1].kwargs['tx_outputs']
        output_values = sorted(o['value'] for o in second_call_outputs)
        assert output_values == [495, 496]
        assert sum(output_values) == 1000 - 9
