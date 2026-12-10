#!/usr/bin/env python

"""Action that sends a Bitcoin transaction."""

import operator

from bips.bip44 import get_private_key, get_xpriv_key
from data.data import prime_input_address, push_tx, utxos
from helpers.configurationhelpers import (
    get_max_tx_fee_percentage,
    get_minimum_output_value,
)
from helpers.feehelpers import (
    get_high_priority_fee,
    get_low_priority_fee,
    get_medium_priority_fee,
)
from helpers.hotwallethelpers import get_address_from_wallet, get_hot_wallet
from helpers.loghelpers import LOG
from inputs.inputs import get_sil
from linker.linker import get_lal, get_lbl, get_lrl, get_lsl
from transactionfactory import make_custom_tx, txhash
from validators.validators import (
    valid_address,
    valid_amount,
    valid_block_height,
    valid_distribution,
    valid_op_return,
    valid_percentage,
    valid_transaction_type,
    valid_xpub,
)

from .action import Action
from .actionresult import ActionResult
from .actiontype import ActionType
from .transactiontype import TransactionType


# Todo add option only_once so the action can not be run multiple times as a safety measure
class SendTransactionAction(Action):
    """Action that sends a Bitcoin transaction."""
    def __init__(self, action_id):
        super().__init__(action_id=action_id)
        self.action_type = ActionType.SENDTRANSACTION

        # These are for the spellbook fees, not to be confused with transaction fees
        self.fee_address = None
        self.fee_percentage = 0
        self.fee_minimum_amount = 1000

        # These are for the transaction fee
        self.tx_fee_type = 'High'
        self.tx_fee = 0

        self.wallet_type = None
        self.sending_address = None
        self.bip44_account = None
        self.bip44_index = None
        self.receiving_address = None
        self.receiving_xpub = None
        self.amount = 0
        self.minimum_amount = None
        self.op_return_data = None
        self.change_address = None
        self.registration_address = None
        self.registration_block_height = None
        self.registration_xpub = None
        self.distribution = None
        self.transaction_type = TransactionType.SEND2SINGLE
        self.minimum_output_value = get_minimum_output_value()
        self.unspent_outputs = None

        self.utxo_confirmations = 1
        self.private_key = None

        # Used to store the txid after it has been sent
        self.txid = None

    def configure(self, **config):
        """
        Configure the action with given config settings

        :param config: A dict containing the configuration settings
                       - config['fee_address']               : An address to send the spellbook fee to
                       - config['fee_percentage']            : The percentage to calculate the spellbook fee
                       - config['wallet_type']               : The type of wallet (Single or BIP44)
                       - config['sending_address']           : The address that will be sending the transaction
                       - config['bip44_account']             : An account number of a BIP44 wallet
                       - config['bip44_index']               : An index number of a BIP44 account
                       - config['receiving_address']         : The address to receive the transaction
                       - config['receiving_xpub']            : The xpub key to derive the receiving addresses from
                       - config['amount']                    : The amount to send
                       - config['minimum_amount']            : The minimum amount that needs to be available
                       - config['registration_address']      : An address used for the registration of a SIL, LBL, LRL or LSL
                       - config['registration_block_height'] : An block height used for the registration of a SIL
                       - config['registration_xpub']         : An xpub key used for the registration of a LBL, LRL or LSL
                       - config['distribution']              : A dict containing a distribution (each address should be a key in the dict with the value being the share)
                       - config['private_key']               : Not supported: supplying it raises ValueError; use the encrypted hot wallet instead
        """
        if 'private_key' in config:
            raise ValueError('Configuring a private key directly on a SendTransaction action is no longer supported and has been removed: a private key would be persisted in plaintext to the public action config (json/public/actions/<id>.json). Use the encrypted hot wallet instead (get_hot_wallet() / the hot_wallet.py CLI) so the key is looked up by sending_address at run time.')

        super().configure(**config)
        if 'fee_address' in config and valid_address(config['fee_address']):
            self.fee_address = config['fee_address']

        if 'fee_percentage' in config and valid_percentage(config['fee_percentage']):
            self.fee_percentage = config['fee_percentage']

        if 'wallet_type' in config and config['wallet_type'] in ['Single', 'BIP44']:
            self.wallet_type = config['wallet_type']

        if 'sending_address' in config and valid_address(config['sending_address']):
            self.sending_address = config['sending_address']

        if 'bip44_account' in config:
            self.bip44_account = config['bip44_account']

        if 'bip44_index' in config:
            self.bip44_index = config['bip44_index']

        if 'receiving_address' in config and valid_address(config['receiving_address']):
            self.receiving_address = config['receiving_address']

        if 'receiving_xpub' in config and valid_xpub(config['receiving_xpub']):
            self.receiving_xpub = config['receiving_xpub']

        if 'amount' in config and valid_amount(config['amount']):
            self.amount = config['amount']

        if 'minimum_amount' in config and valid_amount(config['minimum_amount']):
            self.minimum_amount = config['minimum_amount']

        if 'op_return_data' in config and valid_op_return(config['op_return_data']):
            self.op_return_data = config['op_return_data']

        if 'change_address' in config and valid_address(config['change_address']):
            self.change_address = config['change_address']

        if 'transaction_type' in config and valid_transaction_type(config['transaction_type']):
            self.transaction_type = config['transaction_type']

        if 'minimum_output_value' in config and valid_amount(config['minimum_output_value']):
            self.minimum_output_value = config['minimum_output_value']

        if 'registration_address' in config and valid_address(config['registration_address']):
            self.registration_address = config['registration_address']

        if 'registration_block_height' in config and valid_block_height(config['registration_block_height']):
            self.registration_block_height = config['registration_block_height']

        if 'registration_xpub' in config and valid_xpub(config['registration_xpub']):
            self.registration_xpub = config['registration_xpub']

        if 'distribution' in config and valid_distribution(config['distribution']):
            self.distribution = config['distribution']

        if 'tx_fee_type' in config and config['tx_fee_type'] in ['High', 'Medium', 'Low', 'Fixed']:
            self.tx_fee_type = config['tx_fee_type']

        if 'tx_fee' in config and valid_amount(config['tx_fee']) and self.tx_fee_type == 'Fixed':
            self.tx_fee = config['tx_fee']

        if 'utxo_confirmations' in config and valid_amount(config['utxo_confirmations']):
            self.utxo_confirmations = config['utxo_confirmations']

        # fill in the address in case of a BIP44 hot wallet
        if self.wallet_type == 'BIP44':
            self.sending_address = get_address_from_wallet(self.bip44_account, self.bip44_index)

    def json_encodable(self):
        """
        Get the action config in a json encodable format

        :return: A dict containing the configuration settings
        """
        ret = super().json_encodable()
        ret.update({'fee_address': self.fee_address,
                    'fee_percentage': self.fee_percentage,
                    'wallet_type': self.wallet_type,
                    'sending_address': self.sending_address,
                    'bip44_account': self.bip44_account,
                    'bip44_index': self.bip44_index,
                    'receiving_address': self.receiving_address,
                    'receiving_xpub': self.receiving_xpub,
                    'amount': self.amount,
                    'minimum_amount': self.minimum_amount,
                    'op_return_data': self.op_return_data,
                    'change_address': self.change_address,
                    'transaction_type': self.transaction_type,
                    'minimum_output_value': self.minimum_output_value,
                    'registration_address': self.registration_address,
                    'registration_block_height': self.registration_block_height,
                    'registration_xpub': self.registration_xpub,
                    'tx_fee_type': self.tx_fee_type,
                    'tx_fee': self.tx_fee,
                    'utxo_confirmations': self.utxo_confirmations,
                    'distribution': self.distribution})
        # The private key is intentionally not serialized: it must never be
        # written to json/public/actions/<id>.json nor returned in API output.
        # It is also intentionally not round-tripped: a configured private key
        # does not survive save/reload, and configure() raises a ValueError if
        # a private_key is supplied instead of silently dropping it.
        return ret

    def run(self):
        """
        Run the action

        :return: An ActionResult indicating success or failure
        """
        if self.sending_address is None:
            LOG.error('Can not activate SendTransaction action: sending address is None!')
            return ActionResult(success=False)

        LOG.info(f'Activating SendTransaction action {self.id}')

        # Retrieve the available utxos of the sending address and construct a list of TransactionInput objects containing the necessary information for the inputs of a transaction
        # All available utxos will be used even if a subset would be enough, this is to avoid a scenario where the transaction fee would cause another utxo to be needed
        # which would increase the transaction fee which could cause another utxo to be needed .... and so on
        #
        # The benefit of this is that it will result in automatic consolidation of utxos, in the long run this is preferred otherwise you will end up with many small
        # utxos that might cost more in fees than they are worth
        data = utxos(address=self.sending_address, confirmations=self.utxo_confirmations)
        if 'utxos' in data:
            self.unspent_outputs = [TransactionInput(address=self.sending_address,
                                                     value=utxo['value'],
                                                     output_hash=utxo['output_hash'],
                                                     output_n=utxo['output_n'],
                                                     confirmations=utxo['confirmations']) for utxo in data['utxos']]
        else:
            error_msg = data.get('error', '')
            LOG.error(f'Error while retrieving utxos: {error_msg}')
            return ActionResult(success=False)

        tx_inputs = self.construct_transaction_inputs()
        if len(tx_inputs) == 0:
            return ActionResult(success=False)

        total_value_in_inputs = int(sum([utxo['value'] for utxo in tx_inputs]))
        LOG.info(f'Total available value in utxos: {total_value_in_inputs}')

        if self.minimum_amount is not None and total_value_in_inputs < self.minimum_amount:
            LOG.error(f'SendTransaction action aborted: Total value is less than minimum amount: {self.minimum_amount}')
            return ActionResult(success=False)

        spellbook_fee = self.calculate_spellbook_fee(total_value_in_inputs)

        if self.amount == 0 and total_value_in_inputs < spellbook_fee:
            LOG.error(f'SendTransaction action aborted: Total input value is less than the spellbook fee: {total_value_in_inputs} < {spellbook_fee}')
            return ActionResult(success=False)
        elif total_value_in_inputs < spellbook_fee + self.amount:
            LOG.error(f'SendTransaction action aborted: Total input value is not enough: {total_value_in_inputs} < {self.amount} + {spellbook_fee}')
            return ActionResult(success=False)

        sending_amount = total_value_in_inputs - spellbook_fee if self.amount == 0 else self.amount
        receiving_outputs = self.get_receiving_outputs(sending_amount)

        if len(receiving_outputs) == 0:
            LOG.error('SendTransaction action aborted: There are no receiving outputs!')
            return ActionResult(success=False)

        change_output = None
        # There should only be a change output if we are sending a specific amount, when sending all available funds there should never be a change output
        if self.amount != 0:
            total_value_in_outputs = sum([output.value for output in receiving_outputs])
            change_amount = total_value_in_inputs - total_value_in_outputs - spellbook_fee
            change_address = self.change_address if self.change_address is not None else self.sending_address
            change_output = TransactionOutput(change_address, change_amount)

        spellbook_fee_output = None
        if self.fee_address is not None and spellbook_fee > 0:
            spellbook_fee_output = TransactionOutput(self.fee_address, spellbook_fee)

        # Construct temporary transaction outputs so we can calculate the transaction fee
        tx_outputs = self.construct_transaction_outputs(receiving_outputs=receiving_outputs,
                                                        change_output=change_output,
                                                        spellbook_fee_output=spellbook_fee_output)

        # Get the necessary private keys from the hot wallet if no private key is given
        private_keys = self.get_private_key() if self.private_key is None else {self.sending_address: self.private_key}
        if len(private_keys) == 0:
            return ActionResult(success=False)

        # Make transaction without fee first to get the size
        transaction = make_custom_tx(private_keys=private_keys, tx_inputs=tx_inputs, tx_outputs=tx_outputs, op_return_data=self.op_return_data, allow_zero_conf=self.utxo_confirmations == 0)

        if transaction is None:
            return ActionResult(success=False)

        # Get the transaction fee in satoshis per byte
        if self.tx_fee_type == 'High':
            satoshis_per_byte = get_high_priority_fee()
        elif self.tx_fee_type == 'Medium':
            satoshis_per_byte = get_medium_priority_fee()
        elif self.tx_fee_type == 'Low':
            satoshis_per_byte = get_low_priority_fee()
        elif self.tx_fee_type == 'Fixed' and isinstance(self.tx_fee, int) and self.tx_fee >= 0:
            satoshis_per_byte = self.tx_fee
        elif self.tx_fee_type == 'Fixed':
            raise ValueError(f'Invalid fixed transaction fee amount: {self.tx_fee}')
        else:
            raise NotImplementedError(f'Unknown transaction fee type: {self.tx_fee_type}')

        LOG.info(f'{self.tx_fee_type} transaction fee is {satoshis_per_byte} sat/b')

        # Because the transaction is in hexadecimal, to calculate the size in bytes all we need to do is divide the number of characters by 2
        transaction_size = int(len(transaction) / 2)
        transaction_fee = transaction_size * satoshis_per_byte
        LOG.info(f'Transaction size is {transaction_size} bytes, total transaction fee = {transaction_fee} ({satoshis_per_byte} sat/b)')

        # if the total available amount needs to be sent, then transaction fee should be equally subtracted from all receiving_outputs
        if self.amount == 0:
            total_sending_value = sum([output.value for output in receiving_outputs])
            if total_sending_value < transaction_fee:
                LOG.error(f'Aborting SendTransaction: The total value of the receiving outputs is less than the transaction fee: {total_sending_value} < {transaction_fee}')
                return ActionResult(success=False)

            # Split the transaction fee across the receiving outputs using a largest-remainder
            # distribution so that no satoshis are silently dropped as an extra miner fee when the
            # fee does not divide evenly among the outputs.
            fee_share = int(transaction_fee/len(receiving_outputs))
            remainder = transaction_fee - fee_share * len(receiving_outputs)

            # Subtract 1 extra satoshi from the highest-value outputs first
            sorted_outputs = sorted(receiving_outputs, key=lambda output: output.value, reverse=True)
            for index, receiving_output in enumerate(sorted_outputs):
                extra = 1 if index < remainder else 0
                if receiving_output.value < fee_share + extra:
                    LOG.error(f'Aborting SendTransaction: The value of at least one receiving output is not enough to subtract its share of the transaction fee: {receiving_output.value} < {fee_share + extra}')
                    return ActionResult(success=False)
                else:
                    receiving_output.value -= fee_share + extra

            if remainder != 0:
                LOG.info(f'Distributing {remainder} leftover satoshi(s) of the transaction fee across the highest-value receiving output(s)')

            # Keep the full transaction fee so that everything is accounted for
            transaction_fee = fee_share * len(receiving_outputs) + remainder

        # if a specific amount needs to be sent, then the transaction fee should be subtracted from the change output
        elif self.amount > 0 and change_output is not None:
            if change_output.value < transaction_fee:
                LOG.error(f'Aborting SendTransaction: The value of the change output is less than the transaction fee: {change_output.value} < {transaction_fee}')
                return ActionResult(success=False)
            else:
                change_output.value -= transaction_fee

        # Construct the transaction outputs again now that the transaction fee has been subtracted
        tx_outputs = self.construct_transaction_outputs(receiving_outputs=receiving_outputs,
                                                        change_output=change_output,
                                                        spellbook_fee_output=spellbook_fee_output)

        self.log_transaction_info(tx_inputs=tx_inputs, tx_outputs=tx_outputs)

        # Do a sanity check on the transaction fee compared to the total value in inputs, abort if the fee is to high
        if not self.is_fee_acceptable(transaction_fee=transaction_fee, total_value_in_inputs=total_value_in_inputs):
            return ActionResult(success=False)

        # Now make the real transaction including the transaction fee
        transaction = make_custom_tx(private_keys=private_keys, tx_inputs=tx_inputs, tx_outputs=tx_outputs, op_return_data=self.op_return_data, tx_fee=transaction_fee, allow_zero_conf=self.utxo_confirmations == 0)

        # explicitly delete local variable private_keys for security reasons as soon as possible
        del private_keys

        if transaction is None:
            LOG.error('No transaction to be sent!')
            return ActionResult(success=False)

        LOG.info(f'Raw transaction: {transaction}')

        self.txid = txhash(tx=transaction)
        LOG.info(f'Txid: {self.txid}')

        # Broadcast the transaction to the network
        response = push_tx(tx=transaction)
        if 'success' in response and response['success'] is True:
            return ActionResult(success=True)
        else:
            LOG.error('Broadcasting tx failed: {}'.format(response['error']))
            return ActionResult(success=False)

    def get_private_key(self):
        """
        Get the private key of the sending address from the hot wallet

        :return: a dict containing the private key of the sending address
        """
        private_keys = {}
        hot_wallet = get_hot_wallet()

        if self.wallet_type == 'Single':
            if self.sending_address in hot_wallet:
                private_keys[self.sending_address] = hot_wallet[self.sending_address]
            else:
                LOG.error(f'Private key for address {self.sending_address} not found in hot wallet!')

            # explicitly delete local variable hot_wallet for security reasons as soon as possible
            del hot_wallet

        elif self.wallet_type == 'BIP44':
            xpriv_key = get_xpriv_key(mnemonic=' '.join(hot_wallet['mnemonic']), passphrase=hot_wallet['passphrase'], account=self.bip44_account)
            # explicitly delete local variable hot_wallet for security reasons as soon as possible
            del hot_wallet
            private_keys.update(get_private_key(xpriv_key, self.bip44_index))
        else:
            # explicitly delete local variable hot_wallet for security reasons as soon as possible
            del hot_wallet
            raise NotImplementedError(f'Unknown wallet type: {self.wallet_type}')

        return private_keys

    def calculate_spellbook_fee(self, total_value_in_inputs):
        """
        Calculate the spellbook fee if necessary, this fee should not be confused with the transaction fee
        This fee is an optional percentage-based fee the spellbook will subtract from the value and send to a special fee address
        If the fee is below the specified minimum fee, then the minimum fee is used

        :param total_value_in_inputs: The total value in the transaction inputs (in satoshis)
        :return: The spellbook fee in satoshis
        """
        spellbook_fee = 0
        if self.fee_percentage > 0 and self.fee_address is not None:
            fee_base = total_value_in_inputs if self.amount == 0 else self.amount
            spellbook_fee = int(fee_base * self.fee_percentage/100.0)

            spellbook_fee = max(spellbook_fee, self.fee_minimum_amount)

            LOG.info(f'Spellbook fee: {spellbook_fee}')

        return spellbook_fee

    def construct_transaction_inputs(self):
        """
        Construct a list of dict object containing the necessary information for the inputs of a transaction

        :return: A list of dicts containing the following keys for each utxo: 'address', 'value', 'output' and 'confirmations'
        """

        if self.unspent_outputs is not None and len(self.unspent_outputs) > 0:
            LOG.info(f'Found {len(self.unspent_outputs)} utxos for address {self.sending_address}')
        else:
            LOG.error(f'No utxos found for address {self.sending_address}')

        # Construct the transaction inputs
        tx_inputs = [{'address': utxo.address,
                      'value': utxo.value,
                      'output': utxo.output,  # output needs to be formatted as txid:i
                      'confirmations': utxo.confirmations} for utxo in self.unspent_outputs]

        return tx_inputs

    @staticmethod
    def construct_transaction_outputs(receiving_outputs=None, change_output=None, spellbook_fee_output=None):
        """
        Construct a list of dicts containing the necessary information for the outputs of the transaction

        :param receiving_outputs: A list of TransactionOutput objects for each receiving output
        :param change_output: A TransactionOutput object for the change (optional)
        :param spellbook_fee_output: A TransactionOutput object for the spellbook fee (optional)
        :return: A list of dicts, each containing the 'address' and 'value'
        """
        if receiving_outputs is None:
            receiving_outputs = []

        # Construct the transaction outputs
        tx_outputs = []

        # If there is any change, let it be the first output (once transaction fee is calculated, the fee will be subtracted from the first output)
        if isinstance(change_output, TransactionOutput) and change_output.value > 0:
            tx_outputs.append({'address': change_output.address, 'value': change_output.value})

        # Add each of the receiving outputs
        for receiving_output in receiving_outputs:
            if isinstance(receiving_output, TransactionOutput) and receiving_output.value > 0:
                tx_outputs.append({'address': receiving_output.address, 'value': receiving_output.value})

        # If there is a spellbook fee, add it as the last output
        if isinstance(spellbook_fee_output, TransactionOutput) and spellbook_fee_output.value > 0:
            tx_outputs.append({'address': spellbook_fee_output.address, 'value': spellbook_fee_output.value})

        return tx_outputs

    def get_distribution(self, transaction_type, sending_amount):
        """Get distribution."""
        if not valid_amount(sending_amount) or sending_amount == 0:
            LOG.error(f'Unable to get distribution: invalid sending_amount: {sending_amount}')
            raise ValueError(f'Unable to get distribution: invalid sending_amount: {sending_amount}')

        if transaction_type == 'Send2Single':
            if not valid_address(self.receiving_address):
                LOG.error(f'Unable to get distribution: invalid receiving_address: {self.receiving_address}')
                raise ValueError(f'Unable to get distribution: invalid receiving_address: {self.receiving_address}')
            distribution = {self.receiving_address: sending_amount}

        elif transaction_type == 'Send2Many':
            if not valid_distribution(self.distribution):
                LOG.error(f'Unable to get distribution: invalid distribution: {self.distribution}')
                raise ValueError(f'Unable to get distribution: invalid distribution: {self.distribution}')
            distribution = self.distribution

        elif transaction_type == 'Send2SIL':
            if not valid_address(self.registration_address):
                LOG.error(f'Unable to get distribution: invalid registration_address: {self.registration_address}')
                raise ValueError(f'Unable to get distribution: invalid registration_address: {self.registration_address}')
            if not valid_block_height(self.registration_block_height):
                LOG.error(f'Unable to get distribution: invalid registration_block_height: {self.registration_block_height}')
                raise ValueError(f'Unable to get distribution: invalid registration_block_height: {self.registration_block_height}')

            data = get_sil(address=self.registration_address, block_height=self.registration_block_height)
            if 'SIL' not in data:
                LOG.error(f'Unable to get distribution: invalid SIL data: {data}')
                raise ValueError(f'Unable to get distribution: invalid SIL: {data}')
            distribution = {recipient[0]: recipient[1] for recipient in data['SIL']}

        elif transaction_type == 'Send2LBL':
            if not valid_address(self.registration_address):
                LOG.error(f'Unable to get distribution: invalid registration_address: {self.registration_address}')
                raise ValueError(f'Unable to get distribution: invalid registration_address: {self.registration_address}')
            if not valid_xpub(self.registration_xpub):
                LOG.error(f'Unable to get distribution: invalid registration_xpub: {self.registration_xpub}')
                raise ValueError(f'Unable to get distribution: invalid registration_xpub: {self.registration_xpub}')
            if not valid_block_height(self.registration_block_height):
                LOG.error(f'Unable to get distribution: invalid registration_block_height: {self.registration_block_height}')
                raise ValueError(f'Unable to get distribution: invalid registration_block_height: {self.registration_block_height}')

            data = get_lbl(address=self.registration_address, xpub=self.registration_xpub, block_height=self.registration_block_height)
            if 'LBL' not in data:
                LOG.error(f'Unable to get distribution: invalid LBL data: {data}')
                raise ValueError(f'Unable to get distribution: invalid LBL: {data}')
            distribution = {recipient[0]: recipient[1] for recipient in data['LBL']}

        elif transaction_type == 'Send2LRL':
            if not valid_address(self.registration_address):
                LOG.error(f'Unable to get distribution: invalid registration_address: {self.registration_address}')
                raise ValueError(f'Unable to get distribution: invalid registration_address: {self.registration_address}')
            if not valid_xpub(self.registration_xpub):
                LOG.error(f'Unable to get distribution: invalid registration_xpub: {self.registration_xpub}')
                raise ValueError(f'Unable to get distribution: invalid registration_xpub: {self.registration_xpub}')
            if not valid_block_height(self.registration_block_height):
                LOG.error(f'Unable to get distribution: invalid registration_block_height: {self.registration_block_height}')
                raise ValueError(f'Unable to get distribution: invalid registration_block_height: {self.registration_block_height}')

            data = get_lrl(address=self.registration_address, xpub=self.registration_xpub, block_height=self.registration_block_height)
            if 'LRL' not in data:
                LOG.error(f'Unable to get distribution: invalid LRL data: {data}')
                raise ValueError(f'Unable to get distribution: invalid LRL: {data}')
            distribution = {recipient[0]: recipient[1] for recipient in data['LRL']}

        elif transaction_type == 'Send2LSL':
            if not valid_address(self.registration_address):
                LOG.error(f'Unable to get distribution: invalid registration_address: {self.registration_address}')
                raise ValueError(f'Unable to get distribution: invalid registration_address: {self.registration_address}')
            if not valid_xpub(self.registration_xpub):
                LOG.error(f'Unable to get distribution: invalid registration_xpub: {self.registration_xpub}')
                raise ValueError(f'Unable to get distribution: invalid registration_xpub: {self.registration_xpub}')
            if not valid_block_height(self.registration_block_height):
                LOG.error(f'Unable to get distribution: invalid registration_block_height: {self.registration_block_height}')
                raise ValueError(f'Unable to get distribution: invalid registration_block_height: {self.registration_block_height}')

            data = get_lsl(address=self.registration_address, xpub=self.registration_xpub, block_height=self.registration_block_height)
            if 'LSL' not in data:
                LOG.error(f'Unable to get distribution: invalid LSL data: {data}')
                raise ValueError(f'Unable to get distribution: invalid LSL: {data}')
            distribution = {recipient[0]: recipient[1] for recipient in data['LSL']}

        elif transaction_type == 'Send2LAL':
            if not valid_address(self.sending_address):
                LOG.error(f'Unable to get distribution: invalid sending_address: {self.sending_address}')
                raise ValueError(f'Unable to get distribution: invalid sending_address: {self.sending_address}')
            if not valid_xpub(self.registration_xpub):
                LOG.error(f'Unable to get distribution: invalid registration_xpub: {self.registration_xpub}')
                raise ValueError(f'Unable to get distribution: invalid registration_xpub: {self.registration_xpub}')
            if not valid_block_height(self.registration_block_height):
                LOG.error(f'Unable to get distribution: invalid registration_block_height: {self.registration_block_height}')
                raise ValueError(f'Unable to get distribution: invalid registration_block_height: {self.registration_block_height}')

            # The registration address of a LAL must always be the sending address
            data = get_lal(address=self.sending_address, xpub=self.registration_xpub, block_height=self.registration_block_height)
            if 'LAL' not in data:
                LOG.error(f'Unable to get distribution: invalid LAL data: {data}')
                raise ValueError(f'Unable to get distribution: invalid LAL: {data}')

            LOG.info('LAL: {}'.format(data['LAL']))
            distribution = {}
            for utxo in self.unspent_outputs:
                prime_input_address_data = prime_input_address(utxo.output_hash)
                prime_input_address_of_utxo = prime_input_address_data.get('prime_input_address', None)
                LOG.info(f'Prime input address of {utxo.output_hash} is {prime_input_address_of_utxo}')

                linked_address = [linked_address for input_address, linked_address in data['LAL'] if input_address == prime_input_address_of_utxo]
                # There should be exactly 1 linked address
                if len(linked_address) == 1:
                    # Accumulate instead of overwrite: multiple utxos of the sending address can map to
                    # the same linked address, in which case their values must be summed.
                    distribution[linked_address[0]] = distribution.get(linked_address[0], 0) + utxo.value
                else:
                    LOG.error(f'Something went wrong with the LAL: found {len(linked_address)} linked addresses, should be exactly 1!')
                    raise ValueError(f'Something went wrong with the LAL: found {len(linked_address)} linked addresses, should be exactly 1!')

        else:
            raise NotImplementedError(f'Unknown transaction type {transaction_type}')

        LOG.info(f'distribution: {distribution}')
        return distribution

    def get_receiving_outputs(self, sending_amount):
        """
        Calculate the transaction outputs based on shares in a given distribution and the sending amount

        Each output value must be greater or equal than the minimum output value, otherwise that output is excluded from the distribution

        Important: the total of the output values must be the same as the sending_amount.
                   Rounding errors can leave a small remainder. The remainder is only absorbed into the
                   first output when it is smaller than the minimum output value (genuine rounding dust);
                   a larger remainder would silently re-allocate funds, so in that case the distribution
                   is aborted and an empty list is returned so the caller can fail the action.

        :param sending_amount: The total amount to send in satoshis (integer)
        :return: A list of TransactionOutputs, or an empty list if the distribution cannot be honoured
        """
        distribution = self.get_distribution(transaction_type=self.transaction_type, sending_amount=sending_amount)
        receiving_outputs = []
        remaining_amount = sending_amount

        # Sort the distribution from highest share to lowest share
        sorted_distribution = sorted(distribution.items(), key=operator.itemgetter(1), reverse=True)

        # Calculate the total shares once, before any filtering, so the shares of the remaining items are not inflated
        original_total_shares = float(sum(share for address, share in distribution.items()))

        # Iterate over the sorted distribution without mutating it
        for address, share in sorted_distribution:
            share = share / original_total_shares if original_total_shares > 0 else 0  # Calculate the share, this must be a float between 0 and 1

            receiving_value = int(share * sending_amount)

            if receiving_value < self.minimum_output_value:
                LOG.info(f'Excluding {address} from distribution because output value is less than minimum output value: {receiving_value} < {self.minimum_output_value}')
                continue

            remaining_amount -= receiving_value
            receiving_outputs.append(TransactionOutput(address, receiving_value))
            LOG.info(f'receiving output: {receiving_value} -> {address}')

        return self._finalize_receiving_outputs(receiving_outputs, remaining_amount)

    def _finalize_receiving_outputs(self, receiving_outputs, remaining_amount):
        """
        Absorb any remaining satoshis into the first receiving output, or abort the distribution

        The remainder may only be absorbed when it is genuine rounding dust, i.e. strictly smaller than the
        minimum output value. A remainder that is too large would silently re-allocate funds and is therefore
        treated as a distribution that cannot be honoured, returning an empty list so the caller aborts.
        A negative remainder is corrected defensively by subtracting from the first output, provided that
        the first output remains at or above the minimum output value. As a final money-safety invariant,
        the first output is checked to be at or above the minimum output value; if it is not, an error is
        logged and an empty list is returned.

        :param receiving_outputs: The list of TransactionOutput objects computed so far
        :param remaining_amount: The number of satoshis left unallocated (may be negative in theory)
        :return: The list of TransactionOutputs, or an empty list if the distribution cannot be honoured
        """
        if len(receiving_outputs) == 0:
            LOG.error(f'Distribution cannot be honoured: no receiving output meets the minimum output value of {self.minimum_output_value} and {remaining_amount} Satoshi(s) remain unallocated')
            return []

        if remaining_amount > 0 and remaining_amount < self.minimum_output_value:
            LOG.info(f'Remaining {remaining_amount} Satoshi(s) go to address {receiving_outputs[0].address}')
            receiving_outputs[0].value += remaining_amount
        elif remaining_amount < 0 and abs(remaining_amount) < self.minimum_output_value:
            if receiving_outputs[0].value - abs(remaining_amount) >= self.minimum_output_value:
                LOG.info(f'Removing {abs(remaining_amount)} Satoshi(s) from address {receiving_outputs[0].address} to correct the negative remainder')
                receiving_outputs[0].value -= abs(remaining_amount)
            else:
                LOG.error(f'Unable to correct the negative remainder {remaining_amount}: the first output would fall below the minimum output value of {self.minimum_output_value}')
                return []
        elif remaining_amount != 0:
            LOG.error(f'Distribution cannot be honoured: remainder {remaining_amount} is not smaller than the minimum output value of {self.minimum_output_value}; aborting to avoid silently re-allocating funds')
            return []

        if receiving_outputs[0].value < self.minimum_output_value:
            LOG.error(f'Invariant violation: the first receiving output value {receiving_outputs[0].value} is below the minimum output value {self.minimum_output_value}; aborting to avoid sending an undersized output')
            return []

        return receiving_outputs

    def log_transaction_info(self, tx_inputs, tx_outputs):
        """
        Write information about the transaction in the logs

        :param tx_inputs: The transaction inputs
        :param tx_outputs: The transaction outputs
        """
        if self.amount == 0:
            LOG.info(f'New {self.transaction_type} transaction: sending ALL available funds')
        else:
            LOG.info(f'New {self.transaction_type} transaction: sending {self.amount} satoshis')

        for tx_input in tx_inputs:
            LOG.info('INPUT: {} -> {} ({})'.format(tx_input['address'], tx_input['value'], tx_input['output']))

        for tx_output in tx_outputs:
            LOG.info('OUTPUT: {} -> {}'.format(tx_output['address'], tx_output['value']))

        if self.op_return_data is not None:
            LOG.info(f'OUTPUT: OP_RETURN -> {self.op_return_data}')

    @staticmethod
    def is_fee_acceptable(transaction_fee, total_value_in_inputs):
        """
        Check if we are not paying to much fees compared to the amount we are sending, anything above the max_tx_fee_percentage is too high
        This value is set in the configuration file under the [Transactions] section, 0=no check

        :param transaction_fee: The transaction fee in Satoshis
        :param total_value_in_inputs: The total value in the inputs in Satoshis
        :return: True or False
        """
        tx_fee_percentage = transaction_fee/float(total_value_in_inputs)*100

        if 0 < get_max_tx_fee_percentage() < tx_fee_percentage:
            LOG.error(f'Aborting SendTransaction: The transaction fee is too damn high: {transaction_fee} ({tx_fee_percentage} percent of total input value)')
            return False
        else:
            LOG.info(f'TRANSACTION FEE: {transaction_fee} ({tx_fee_percentage} percent of total input value)')
            return True


class TransactionInput:
    """Represents a transaction input with address, value, output hash, and confirmations."""
    def __init__(self, address, value, output_hash, output_n, confirmations):
        self.address = address
        self.value = value
        self.output_hash = output_hash
        self.output_n = output_n
        self.confirmations = confirmations

        self.output = f'{self.output_hash}:{self.output_n}'


class TransactionOutput:
    """Represents a transaction output with an address and an amount in satoshis."""
    def __init__(self, address, amount):
        self.address = address
        self.value = amount
