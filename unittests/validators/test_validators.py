#!/usr/bin/env python
import os
import socket
from unittest import mock

import pytest

import helpers.configurationhelpers
from action.actiontype import ActionType
from validators import validators


class TestValidators:
    def test_pytest(self):
        print('testing pytest...',)
        assert True

    @pytest.mark.parametrize('address, expected, description', [
        ['1Robbk6PuJst6ot6ay2DcVugv8nxfJh5y', True, "Normal valid address"],
        ['1Robbk6PuJst6ot6ay2DcVugv8nxfJh5y', True, "unicode valid address"],
        ['1SansacmMr38bdzGkzruDVajEsZuiZHx9', True, "Normal valid address"],
        ['1BAZ9hiAsMdSyw8CMeUoH4LeBnj7u6D7o8', True, "Normal valid address"],
        ['3AL6xh1qn4m83ni9vfTh6WarHBn1Ew1CZk', True, "Multisig valid address"],
        ['bc1p0xlxvlhemja6c4dqv22uapctqupfhlxm9h8z3k2e72q4k9hcz7vqzk5jj0', True, "Valid taproot address"],
        ['4Robbk6PuJst6ot6ay2DcVugv8nxfJh5y', False, "invalid address, starts with 4"],
        ['1Rlbbk6PuJst6ot6ay2DcVugv8nxfJh5y', False, "invalid address, contains l"],
        ['1RObbk6PuJst6ot6ay2DcVugv8nxfJh5y', False, "invalid address, contains O"],
        ['1RIbbk6PuJst6ot6ay2DcVugv8nxfJh5y', False, "invalid address, contains I"],
        ['123456789a123456789a12345', False, "address shorter than 26 characters"],
        ['123456789a123456789a123456789a123456', False, "address longer than 35 characters"],
        ['', False, 'empty string'],
        [None, False, 'None value'],
    ])
    def test_valid_address_mainnet(self, address, expected, description):
        helpers.configurationhelpers.get_use_testnet = mock.MagicMock(return_value=False)
        print(description)
        assert validators.valid_address(address) == expected, description

    @pytest.mark.parametrize('address, expected, description', [
        ['miwEV9pnnQtetsETmdVLzLmrw3jcT3QKdb', True, "Normal valid address"],
        ['miwEV9pnnQtetsETmdVLzLmrw3jcT3QKdb', True, "unicode valid address"],
        ['2NA61aPdv3JAVcqwJSHvUcygkJeWaWsMKJ8', True, "Multisig valid address"],
        ['1iwEV9pnnQtetsETmdVLzLmrw3jcT3QKdb', False, "invalid address, starts with 1"],
        ['mlwEV9pnnQtetsETmdVLzLmrw3jcT3QKdb', False, "invalid address, contains l"],
        ['m0wEV9pnnQtetsETmdVLzLmrw3jcT3QKdb', False, "invalid address, contains O"],
        ['mIwEV9pnnQtetsETmdVLzLmrw3jcT3QKdb', False, "invalid address, contains I"],
        ['m23456789a123456789a12345', False, "address shorter than 26 characters"],
        ['m23456789a123456789a123456789a123456', False, "address longer than 35 characters"],
        ['', False, 'empty string'],
        [None, False, 'None value'],
    ])
    def test_valid_address_testnet(self, address, expected, description):
        helpers.configurationhelpers.get_use_testnet = mock.MagicMock(return_value=True)
        print(description)
        assert validators.valid_address(address) == expected, description

    @pytest.mark.parametrize('xpub, expected, description', [
        ['xpub6CUvzHsNLcxthhGJesNDPSh2gicdHLPAAeyucP2KW1vBKEMxvDWCYRJZzM4g7mNiQ4Zb9nG4y25884SnYAr1P674yQipYLU8pP5z8AmahmD', True, 'valid xpub'],
        ['6CUvzHsNLcxthhGJesNDPSh2gicdHLPAAeyucP2KW1vBKEMxvDWCYRJZzM4g7mNiQ4Zb9nG4y25884SnYAr1P674yQipYLU8pP5z8AmahmD', False, 'no xpub at beginning'],
        ['', False, 'empty string'],
        [None, False, 'None value'],
    ])
    def test_valid_xpub_mainnet(self, xpub, expected, description):
        helpers.configurationhelpers.get_use_testnet = mock.MagicMock(return_value=False)
        print(description)
        assert validators.valid_xpub(xpub) == expected, description

    @pytest.mark.parametrize('xpub, expected, description', [
        ['tpub6CUvzHsNLcxthhGJesNDPSh2gicdHLPAAeyucP2KW1vBKEMxvDWCYRJZzM4g7mNiQ4Zb9nG4y25884SnYAr1P674yQipYLU8pP5z8AmahmD', True, 'valid xpub'],
        ['6CUvzHsNLcxthhGJesNDPSh2gicdHLPAAeyucP2KW1vBKEMxvDWCYRJZzM4g7mNiQ4Zb9nG4y25884SnYAr1P674yQipYLU8pP5z8AmahmD', False, 'no xpub at beginning'],
        ['', False, 'empty string'],
        [None, False, 'None value'],
    ])
    def test_valid_xpub_testnet(self, xpub, expected, description):
        helpers.configurationhelpers.get_use_testnet = mock.MagicMock(return_value=True)
        print(description)
        assert validators.valid_xpub(xpub) == expected, description

    @pytest.mark.parametrize('txid, expected, description', [
        ['bdd523f0171814cc1dcd28cb851ba9e68eb8f26eca03e4d3b0d0c6ca7d20d0b7', True, 'valid txid'],
        ['Bdd523f0171814cc1dcd28cb851ba9e68eb8f26eca03e4d3b0d0c6ca7d20d0b7', False, 'capital B'],
        ['gdd523f0171814cc1dcd28cb851ba9e68eb8f26eca03e4d3b0d0c6ca7d20d0b7', False, 'letter g'],
        ['bdd523f0171814cc1dcd28cb851ba9e68eb8f26eca03e4d3b0d0c6ca7d20d0b', False, '63 characters'],
        ['bdd523f0171814cc1dcd28cb851ba9e68eb8f26eca03e4d3b0d0c6ca7d20d0b77', False, '64 characters'],
        ['', False, 'empty string'],
        [None, False, 'None value'],
    ])
    def test_valid_txid(self, txid, expected, description):
        print(description)
        assert validators.valid_txid(txid) == expected

    @pytest.mark.parametrize('text, expected, description', [
        ['this is a valid description', True, 'valid description'],
        ['aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa', False, 'too long'],
        ['', True, 'empty string'],
        [None, False, 'None value'],
    ])
    def test_valid_description(self, text, expected, description):
        print(description)
        assert validators.valid_description(text) == expected

    @pytest.mark.parametrize('message, expected, description', [
        ['test', True, 'valid op_return'],
        ['aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa', False, 'invalid op_return: 81 characters'],
        ['', False, 'empty string'],
        [None, False, 'None value'],
    ])
    def test_valid_op_return(self, message, expected, description):
        print(description)
        assert validators.valid_op_return(message) == expected

    @pytest.mark.parametrize('message, expected, description', [
        ['@0:NAME=Robb Stark', True, 'valid message'],
        ['@0:NAME=Sansa Stark', True, 'valid message'],
        ['@0:HOUSE=Stark|@1:HOUSE=Stark', True, 'valid message'],
        ['0@1:RELATION=Brother|1@0:RELATION=Sister', True, 'valid message'],
        ['this message has exactly 80 characters and should be accepted by the blockchain!', False, 'invalid message'],
        ['test', False, 'invalid message'],
        ['@0:HOUSEStark|@1:HOUSE=Stark', False, 'invalid first part'],
        ['@0:HOUSE=Stark|@1:HOUSEStark', False, 'invalid second part'],
        ['0:NAME=Robb Stark', False, 'no @ character'],
        ['@0NAME=Robb Stark', False, 'no : character'],
        ['@0:NAMERobb Stark', False, 'no = character'],
        ['d@0:NAME=Robb Stark', False, 'FROM is not an integer or empty'],
        ['@d:NAME=Robb Stark', False, 'TO is not an integer'],
        ['@0:N_AME=Robb Stark', False, '_ in variable name'],
        ['@0:N AME=Robb Stark', False, 'whitespace in variable name'],
        ['@0:NAME=Robb? Stark', False, '? character in value'],
        ['@0:NAME=Robb\nStark', False, 'newline character in value'],
        ['@0:NAME=Robb\rStark', False, 'return character in value'],
        ['@0:NAME=Robb\tStark', False, 'tab character in value'],
        ['@0:NAME=Robb\fStark', False, 'form feed character in value'],
        ['', False, 'empty string'],
        [None, False, 'None value'],
    ])
    def test_valid_blockprofile_message(self, message, expected, description):
        print(description)
        assert validators.valid_blockprofile_message(message) == expected

    @pytest.mark.parametrize('text, expected, description', [
        ['qsddsqfazer', True, 'valid text'],
        [123456, False, 'invalid text'],
        ['', True, 'empty string'],
        [None, False, 'None value'],
    ])
    def test_valid_text(self, text, expected, description):
        print(description)
        assert validators.valid_text(text) == expected

    @pytest.mark.parametrize('url, expected, description', [
        ['http://www.valyrian.tech', True, 'valid url'],
        ['www.valyrian.tech', True, 'valid url'],
        ['http://foo.com/blah_blah', True, 'valid url'],
        ['http://foo.com/blah_blah/', True, 'valid url'],
        ['http://foo.com/blah_blah_(wikipedia)', True, 'valid url'],
        ['http://foo.com/blah_blah_(wikipedia)_(again)', True, 'valid url'],
        ['http://www.example.com/wpstyle/?p=364', True, 'valid url'],
        ['https://www.example.com/foo/?bar=baz&inga=42&quux', True, 'valid url'],
        ['http://userid:password@example.com:8080', True, 'valid url'],
        ['http://userid:password@example.com:8080/ 	', True, 'valid url'],
        ['http://userid@example.com', True, 'valid url'],
        ['http://userid@example.com/', True, 'valid url'],
        ['http://userid@example.com:8080', True, 'valid url'],
        ['http://userid@example.com:8080/', True, 'valid url'],
        ['http://userid:password@example.com', True, 'valid url'],
        ['http://userid:password@example.com/', True, 'valid url'],
        ['http://142.42.1.1/', True, 'valid url'],
        ['http://142.42.1.1:8080/', True, 'valid url'],
        ['http://foo.com/blah_(wikipedia)#cite-1', True, 'valid url'],
        ['http://foo.com/(something)?after=parens', True, 'valid url'],
        ['http://code.google.com/events/#&product=browser', True, 'valid url'],
        ['http://foo.bar/?q=Test%20URL-encoded%20stuff', True, 'valid url'],
        ["http://-.~_!$&'()*+,;=:%40:80%2f::::::@example.com", True, 'valid url'],
        ['http://1337.net', True, 'valid url'],
        ['http://a.b-c.de', True, 'valid url'],
        ['http://223.255.255.254', True, 'valid url'],
        ['http://', False, 'invalid url'],
        # ['http://.', False, 'invalid url'],
        # ['http://..', False, 'invalid url'],
        # ['http://foo.bar?q=Spaces should be encoded', False, 'spaces should be encoded'],
        ['http:// shouldfail.com', False, 'invalid url'],
        ['www.google.com', True, 'valid url'],
        [123456, False, 'invalid url'],
        ['', False, 'empty string'],
        [None, False, 'None value'],
    ])
    def test_valid_url(self, url, expected, description):
        print(description)
        assert validators.valid_url(url) == expected

    @pytest.mark.parametrize('text, expected, description', [
        ['Wouter Glorieux', True, 'valid creator'],
        [123456, False, 'invalid creator'],
        ['', False, 'empty string'],
        [None, False, 'None value'],
    ])
    def test_valid_creator(self, text, expected, description):
        print(description)
        assert validators.valid_creator(text) == expected

    @pytest.mark.parametrize('email, expected, description', [
        ['info@valyrian.tech', True, 'valid email'],
        ['infovalyrian.tech', False, 'invalid email, no @'],
        ['info@valyriantech', False, 'invalid email, no . in domain'],
        ['', False, 'empty string'],
        [None, False, 'None value'],
    ])
    def test_valid_email(self, email, expected, description):
        print(description)
        assert validators.valid_email(email) == expected

    @pytest.mark.parametrize('amount, expected, description', [
        [0, True, 'valid amount: 0'],
        [1, True, 'valid amount: 1'],
        [-1, False, 'negative amount'],
        [1.5, False, 'floating point number'],
        ['a', False, 'string'],
        ['', False, 'empty string'],
        [None, False, 'None value'],
    ])
    def test_valid_amount(self, amount, expected, description):
        print(description)
        assert validators.valid_amount(amount) == expected

    @pytest.mark.parametrize('block_height, expected, description', [
        [0, True, 'valid block_height: 0'],
        [1, True, 'valid block_height: 1'],
        [350000, True, 'valid block_height: 350000'],
        [-1, False, 'negative number'],
        [1.5, False, 'floating point number'],
        ['', False, 'empty string'],
        [None, False, 'None value'],
    ])
    def test_valid_block_height(self, block_height, expected, description):
        print(description)
        assert validators.valid_block_height(block_height) == expected

    @pytest.mark.parametrize('percentage, expected, description', [
        [0, True, 'valid percentage: 0'],
        [1, True, 'valid percentage: 1'],
        [50, True, 'valid percentage: 50'],
        [100, True, 'valid percentage: 100'],
        [-1, False, 'negative number'],
        [100.1, False, 'higher than 100'],
        [1.5, True, 'floating point number'],
        ['', False, 'empty string'],
        [None, False, 'None value'],
    ])
    def test_valid_percentage(self, percentage, expected, description):
        print(description)
        assert validators.valid_percentage(percentage) == expected

    @pytest.mark.parametrize('url, expected, description', [
        ['http://youtu.be/C0DPdy98e4c', True, 'valid youtube id'],
        ['http://www.youtube.com/watch?v=lK-zaWCp-co&feature=g-all-u&context=G27a8a4aFAAAAAAAAAAA', True, 'valid youtube id'],
        ['http://youtu.be/AXaoi6dz59A', True, 'valid youtube id'],
        ['youtube.com/watch?gl=NL&hl=nl&feature=g-vrec&context=G2584313RVAAAAAAAABA&v=35LqQPKylEA', True, 'valid youtube id'],
        ['https://youtube.com/watch?gl=NL&hl=nl&feature=g-vrec&context=G2584313RVAAAAAAAABA&v=35LqQPKylEA', True, 'valid youtube id'],
        [0, False, 'invalid id'],
        ['', False, 'empty string'],
        ['www.youtube.com', False, 'no video id'],
        ['http://www.mytube.com/watch?v=35LqQPKylEA', False, 'mytube.com'],
        [None, False, 'None value'],
    ])
    def test_valid_youtube(self, url, expected, description):
        print(description)
        assert validators.valid_youtube(url) == expected

    @pytest.mark.parametrize('url, expected, description', [
        ['C0DPdy98e4c', True, 'valid youtube id'],
        ['C0DPdy98e4', False, 'too short'],
        ['C0DPdy98e4c1', False, 'too long'],
        [0, False, 'invalid id'],
        ['', False, 'empty string'],
        ['www.youtube.com', False, 'no video id'],
        [None, False, 'None value'],
    ])
    def test_valid_youtube_id(self, url, expected, description):
        print(description)
        assert validators.valid_youtube_id(url) == expected

    @pytest.mark.parametrize('key, expected, description', [
        ['KyH94vd8icQJ67aqqLRT5p33YFtYSgkGTdMWYA2suZaNJrjxNnFY', True, 'valid private key'],
        ['KwWu5FynetG6q8n7kzEmgdGtx3F5J9fQhvukQb9mCXCTpyzjoVtk', True, 'valid private key'],
        ['L4BgVKq9nibtSKsWyRMBrx78DnYVQNNzYNegtp4n2mtUZigA6a5P', True, 'valid private key'],
        ['L2ZC36oFWRvxqrD8PL6KCfM2zTjB4Z5bEdKmuqhbtLFg1c2a7xHg', True, 'valid private key'],
        ['5K2QLxgw38v1RD4CeEPW3eEbtXygSGstFsNUPr6aHAM6DRND1mW', True, 'valid private key'],
        [0, False, 'invalid private key: 0'],
        ['', False, 'empty string'],
        [None, False, 'None value'],
    ])
    def test_valid_private_key(self, key, expected, description):
        print(description)
        assert validators.valid_private_key(key) == expected

    @pytest.mark.parametrize('distribution, expected, description', [
        [{'1Robbk6PuJst6ot6ay2DcVugv8nxfJh5y': 100000,
          '1SansacmMr38bdzGkzruDVajEsZuiZHx9': 400000,
          '1BAZ9hiAsMdSyw8CMeUoH4LeBnj7u6D7o8': 500000}, True, 'valid distribution'],

        [{'1Robbk6PuJst6ot6ay2DcVugv8nxfJh5y': 'a',
          '1SansacmMr38bdzGkzruDVajEsZuiZHx9': 400000,
          '1BAZ9hiAsMdSyw8CMeUoH4LeBnj7u6D7o8': 500000}, False, 'value not a integer'],

        [{'4Robbk6PuJst6ot6ay2DcVugv8nxfJh5y': 100000,
          '1SansacmMr38bdzGkzruDVajEsZuiZHx9': 400000,
          '1BAZ9hiAsMdSyw8CMeUoH4LeBnj7u6D7o8': 500000}, False, 'address not valid'],

        [{}, False, 'empty dict'],
        ['', False, 'empty string'],
        [None, False, 'None value'],
    ])
    def test_valid_distribution(self, distribution, expected, description):
        helpers.configurationhelpers.get_use_testnet = mock.MagicMock(return_value=False)
        print(description)
        assert validators.valid_distribution(distribution) == expected

    @pytest.mark.parametrize('outputs, expected, description', [
        [[('1Robbk6PuJst6ot6ay2DcVugv8nxfJh5y', 50000), ('1SansacmMr38bdzGkzruDVajEsZuiZHx9', 50000)], True, 'valid outputs'],
        [[('1SansacmMr38bdzGkzruDVajEsZuiZHx9', 50000)], True, 'valid outputs'],
        [[('1SansacmMr38bdzGkzruDVajEsZuiZHx9', 'q')], False, 'invalid outputs: second parameter not an integer'],
        ['', False, 'empty string'],
        [None, False, 'None value'],
    ])
    def test_valid_outputs(self, outputs, expected, description):
        helpers.configurationhelpers.get_use_testnet = mock.MagicMock(return_value=False)
        print(description)
        assert validators.valid_outputs(outputs) == expected

    @pytest.mark.parametrize('address, expected, description', [
        ["BC1QW508D6QEJXTDG4Y5R3ZARVARY0C5XW7KV8F3T4", True, "Valid bech32 address"],
        ["bc1pw508d6qejxtdg4y5r3zarvary0c5xw7kw508d6qejxtdg4y5r3zarvary0c5xw7k7grplx", False, "Invalid: v1 witness with bech32 checksum"],
        ["BC1SW50QA3JX3S", False, "Invalid: v16 witness with bech32 checksum"],
        ["bc1zw508d6qejxtdg4y5r3zarvaryvg6kdaj", False, "Invalid: v2 witness with bech32 checksum"],
        ["bc1p0xlxvlhemja6c4dqv22uapctqupfhlxm9h8z3k2e72q4k9hcz7vqzk5jj0", True, "Valid taproot bech32m address"],

        ["tc1qw508d6qejxtdg4y5r3zarvary0c5xw7kg3g4ty", False, "Invalid human-readable part"],
        ["bc1qw508d6qejxtdg4y5r3zarvary0c5xw7kv8f3t5", False, "Invalid checksum"],
        # ["BC13W508D6QEJXTDG4Y5R3ZARVARY0C5XW7KN40WF2",False, "Invalid witness version"],
        ["bc1rw5uspcuh", False, "Invalid program length"],
        ["bc10w508d6qejxtdg4y5r3zarvary0c5xw7kw508d6qejxtdg4y5r3zarvary0c5xw7kw5rljs90", False, "Invalid program length"],
        # ["BC1QR508D6QEJXTDG4Y5R3ZARVARYV98GJ9P", False, "Invalid program length for witness version 0 (per BIP141)"],
        # ["bc1zw508d6qejxtdg4y5r3zarvaryvqyzf3du", False, "zero padding of more than 4 bits"],
        ["bc1gmk9yu", False, "Empty data section"],
    ])
    def test_valid_bech32_address_mainnet(self, address, expected, description):
        helpers.configurationhelpers.get_use_testnet = mock.MagicMock(return_value=False)
        print(description)
        assert validators.valid_bech32_address(address) == expected

    @pytest.mark.parametrize('address, expected, description', [
        ["tb1qrp33g0q5c5txsp9arysrx4k6zdkfs4nce4xj0gdcccefvpysxf3q0sl5k7", True, "Valid bech32 address"],
        ["tb1qqqqqp399et2xygdj5xreqhjjvcmzhxw4aywxecjdzew6hylgvsesrxh6hy", True, "Valid bech32 address"],
        ["tb1pqqqqp399et2xygdj5xreqhjjvcmzhxw4aywxecjdzew6hylgvsesf3hn0c", True, "Valid taproot bech32m address"],

        ["tb1qrp33g0q5c5txsp9arysrx4k6zdkfs4nce4xj0gdcccefvpysxf3q0sL5k7", False, "Mixed case"],
        # ["tb1qrp33g0q5c5txsp9arysrx4k6zdkfs4nce4xj0gdcccefvpysxf3pjxtptv", False, "Non-zero padding in 8-to-5 conversion"],
    ])
    def test_valid_bech32_address_testnet(self, address, expected, description):
        helpers.configurationhelpers.get_use_testnet = mock.MagicMock(return_value=True)
        print(description)
        assert validators.valid_bech32_address(address) == expected

    @pytest.mark.parametrize('status, expected, description', [
        ['Pending', True, 'valid status: Pending'],
        ['Active', True, 'valid status: Active'],
        ['Disabled', True, 'valid status: Disabled'],
        ['Succeeded', True, 'valid status: Succeeded'],
        ['Failed', True, 'valid status: Failed'],
        ['Invalid', False, 'invalid status'],
        ['pending', False, 'lowercase pending'],
        ['', False, 'empty string'],
        [None, False, 'None value'],
    ])
    def test_valid_status(self, status, expected, description):
        print(description)
        assert validators.valid_status(status) == expected

    @pytest.mark.parametrize('visibility, expected, description', [
        ['Public', True, 'valid visibility: Public'],
        ['Private', True, 'valid visibility: Private'],
        ['public', False, 'lowercase public'],
        ['Hidden', False, 'invalid visibility'],
        ['', False, 'empty string'],
        [None, False, 'None value'],
    ])
    def test_valid_visibility(self, visibility, expected, description):
        print(description)
        assert validators.valid_visibility(visibility) == expected

    @pytest.mark.parametrize('trigger_type, expected, description', [
        ['Manual', True, 'valid trigger type: Manual'],
        ['Balance', True, 'valid trigger type: Balance'],
        ['Received', True, 'valid trigger type: Received'],
        ['Sent', True, 'valid trigger type: Sent'],
        ['Block_height', True, 'valid trigger type: Block_height'],
        ['Timestamp', True, 'valid trigger type: Timestamp'],
        ['Recurring', True, 'valid trigger type: Recurring'],
        ['TriggerStatus', True, 'valid trigger type: TriggerStatus'],
        ['DeadMansSwitch', True, 'valid trigger type: DeadMansSwitch'],
        ['SignedMessage', True, 'valid trigger type: SignedMessage'],
        ['Invalid', False, 'invalid trigger type'],
        ['manual', False, 'lowercase manual'],
        ['', False, 'empty string'],
        [None, False, 'None value'],
    ])
    def test_valid_trigger_type(self, trigger_type, expected, description):
        print(description)
        assert validators.valid_trigger_type(trigger_type) == expected

    @pytest.mark.parametrize('action_type, expected, description', [
        [value, True, f'valid action type: {value}'] for value in ActionType.all()
    ] + [
        ['Invalid', False, 'invalid action type'],
        ['command', False, 'lowercase command'],
        ['', False, 'empty string'],
        [None, False, 'None value'],
    ])
    def test_valid_action_type(self, action_type, expected, description):
        print(description)
        assert validators.valid_action_type(action_type) == expected

    @pytest.mark.parametrize('transaction_type, expected, description', [
        ['Send2Single', True, 'valid transaction type: Send2Single'],
        ['Send2Many', True, 'valid transaction type: Send2Many'],
        ['Send2SIL', True, 'valid transaction type: Send2SIL'],
        ['Send2LBL', True, 'valid transaction type: Send2LBL'],
        ['Send2LRL', True, 'valid transaction type: Send2LRL'],
        ['Send2LSL', True, 'valid transaction type: Send2LSL'],
        ['Send2LAL', True, 'valid transaction type: Send2LAL'],
        ['Invalid', False, 'invalid transaction type'],
        ['send2single', False, 'lowercase send2single'],
        ['', False, 'empty string'],
        [None, False, 'None value'],
    ])
    def test_valid_transaction_type(self, transaction_type, expected, description):
        print(description)
        assert validators.valid_transaction_type(transaction_type) == expected

    @pytest.mark.parametrize('actions, expected, description', [
        [['action1', 'action2'], True, 'valid actions list'],
        [['action1'], True, 'single action'],
        [[], True, 'empty list is valid'],
        [['action1', 123], False, 'list with non-string element'],
        ['action1', False, 'string instead of list'],
        [None, False, 'None value'],
    ])
    def test_valid_actions(self, actions, expected, description):
        print(description)
        assert validators.valid_actions(actions) == expected

    @pytest.mark.parametrize('timestamp, expected, description', [
        [1, True, 'valid timestamp: 1'],
        [1609459200, True, 'valid timestamp: 2021-01-01'],
        [0, False, 'zero timestamp'],
        [-1, False, 'negative timestamp'],
        [1.5, False, 'float timestamp'],
        ['1609459200', False, 'string timestamp'],
        [None, False, 'None value'],
    ])
    def test_valid_timestamp(self, timestamp, expected, description):
        print(description)
        assert validators.valid_timestamp(timestamp) == expected

    @pytest.mark.parametrize('phase, expected, description', [
        [0, True, 'valid phase: 0'],
        [1, True, 'valid phase: 1'],
        [2, True, 'valid phase: 2'],
        [3, True, 'valid phase: 3'],
        [4, True, 'valid phase: 4'],
        [5, True, 'valid phase: 5'],
        [6, False, 'invalid phase: 6'],
        [-1, False, 'negative phase'],
        ['0', False, 'string phase'],
        [None, False, 'None value'],
    ])
    def test_valid_phase(self, phase, expected, description):
        print(description)
        assert validators.valid_phase(phase) == expected

    @pytest.mark.parametrize('script, expected, description', [
        [123, False, 'non-string script'],
        ['script.txt', False, 'script without .py extension'],
        ['nonexistent.py', False, 'script file does not exist'],
        ['Echo.py', True, 'valid script in spellbookscripts directory'],
        ['Notary/Notary.py', True, 'valid script in apps directory'],
    ])
    def test_valid_script(self, script, expected, description):
        print(description)
        assert validators.valid_script(script) == expected

    @pytest.mark.parametrize('outputs, expected, description', [
        [[('1Robbk6PuJst6ot6ay2DcVugv8nxfJh5y',)], False, 'tuple with only 1 element'],
        [[('1Robbk6PuJst6ot6ay2DcVugv8nxfJh5y', 50000, 'extra')], False, 'tuple with 3 elements'],
        [[[]], False, 'empty inner list'],
        [[('1Robbk6PuJst6ot6ay2DcVugv8nxfJh5y', 0)], False, 'amount is 0'],
        [[('1Robbk6PuJst6ot6ay2DcVugv8nxfJh5y', -1)], False, 'negative amount'],
        [[('4InvalidAddress', 50000)], False, 'invalid address in output'],
        [[], False, 'empty list'],
    ])
    def test_valid_outputs_edge_cases(self, outputs, expected, description):
        helpers.configurationhelpers.get_use_testnet = mock.MagicMock(return_value=False)
        print(description)
        assert validators.valid_outputs(outputs) == expected

    def test_valid_bech32_address_non_string(self):
        helpers.configurationhelpers.get_use_testnet = mock.MagicMock(return_value=False)
        assert not validators.valid_bech32_address(12345)
        assert not validators.valid_bech32_address(None)
        assert not validators.valid_bech32_address(['bc1qw508d6qejxtdg4y5r3zarvary0c5xw7kv8f3t4'])


class TestValidWebhookUrl:
    """Tests for valid_webhook_url (SSRF-safe webhook URL validation)."""

    @staticmethod
    def _getaddrinfo_result(*ips):
        return [(mock.ANY, mock.ANY, mock.ANY, '', (ip, 0)) for ip in ips]

    @pytest.mark.parametrize('url', [
        123456,
        None,
        ['http://example.com'],
    ])
    def test_valid_webhook_url_non_string(self, url):
        assert not validators.valid_webhook_url(url)

    def test_valid_webhook_url_invalid_url(self):
        assert not validators.valid_webhook_url('not_a_valid_url')

    def test_valid_webhook_url_non_http_scheme(self):
        assert not validators.valid_webhook_url('ftp://example.com')

    def test_valid_webhook_url_empty_hostname(self):
        assert not validators.valid_webhook_url('www.example.com')

    @mock.patch('validators.validators.urlparse', side_effect=ValueError('bad url'))
    def test_valid_webhook_url_parse_error(self, _mock_urlparse):
        assert not validators.valid_webhook_url('http://example.com')

    @mock.patch('validators.validators.socket.getaddrinfo')
    def test_valid_webhook_url_public_host(self, mock_getaddrinfo):
        mock_getaddrinfo.return_value = self._getaddrinfo_result('8.8.8.8')
        assert validators.valid_webhook_url('http://example.com')

    @pytest.mark.parametrize('ip', [
        '10.0.0.1',
        '172.16.0.1',
        '172.31.255.255',
        '192.168.0.1',
        '127.0.0.1',
        '169.254.169.254',
        '0.0.0.0',
        '255.255.255.255',
        '224.0.0.1',
        '100.64.0.1',
        '::1',
    ])
    @mock.patch('validators.validators.socket.getaddrinfo')
    def test_valid_webhook_url_non_public(self, mock_getaddrinfo, ip):
        mock_getaddrinfo.return_value = self._getaddrinfo_result(ip)
        assert not validators.valid_webhook_url('http://example.com')

    @mock.patch('validators.validators.socket.getaddrinfo')
    def test_valid_webhook_url_multi_address_rejects(self, mock_getaddrinfo):
        mock_getaddrinfo.return_value = self._getaddrinfo_result('8.8.8.8', '10.0.0.1')
        assert not validators.valid_webhook_url('http://example.com')

    def test_valid_webhook_url_bracketed_ipv6_rejected(self):
        # URL_REGEX does not match bracketed IPv6 hosts, so valid_url rejects
        # this URL and valid_webhook_url must reflect that real behavior.
        assert not validators.valid_webhook_url('http://[2001:4860:4860::8888]/')

    @mock.patch('validators.validators.socket.getaddrinfo')
    def test_valid_webhook_url_zone_id(self, mock_getaddrinfo):
        mock_getaddrinfo.return_value = [(mock.ANY, mock.ANY, mock.ANY, '', ('fe80::1%eth0', 0))]
        assert not validators.valid_webhook_url('http://example.com')

    @mock.patch('validators.validators.socket.getaddrinfo', side_effect=socket.gaierror('no such host'))
    def test_valid_webhook_url_gai_error(self, mock_getaddrinfo):
        assert not validators.valid_webhook_url('http://example.com')


class TestResolveAndValidateWebhookUrl:
    """Tests for resolve_and_validate_webhook_url (SSRF-safe IP resolution helper)."""

    @staticmethod
    def _getaddrinfo_result(*ips):
        return [(mock.ANY, mock.ANY, mock.ANY, '', (ip, 0)) for ip in ips]

    @mock.patch('validators.validators.socket.getaddrinfo')
    def test_returns_resolved_ip(self, mock_getaddrinfo):
        mock_getaddrinfo.return_value = self._getaddrinfo_result('8.8.8.8')
        assert validators.resolve_and_validate_webhook_url('http://example.com/webhook') == '8.8.8.8'

    @mock.patch('validators.validators.socket.getaddrinfo')
    def test_returns_first_of_multiple_public_ips(self, mock_getaddrinfo):
        mock_getaddrinfo.return_value = self._getaddrinfo_result('8.8.8.8', '8.8.4.4')
        assert validators.resolve_and_validate_webhook_url('http://example.com/webhook') == '8.8.8.8'

    @mock.patch('validators.validators.socket.getaddrinfo')
    def test_returns_none_for_non_public(self, mock_getaddrinfo):
        mock_getaddrinfo.return_value = self._getaddrinfo_result('127.0.0.1')
        assert validators.resolve_and_validate_webhook_url('http://example.com/webhook') is None

    def test_returns_none_for_invalid_url(self):
        assert validators.resolve_and_validate_webhook_url('not_a_valid_url') is None

    def test_returns_none_for_non_http_scheme(self):
        assert validators.resolve_and_validate_webhook_url('ftp://example.com') is None

    def test_returns_none_for_empty_hostname(self):
        assert validators.resolve_and_validate_webhook_url('www.example.com') is None

    @mock.patch('validators.validators.urlparse', side_effect=ValueError('bad url'))
    def test_returns_none_for_parse_error(self, _mock_urlparse):
        assert validators.resolve_and_validate_webhook_url('http://example.com') is None

    @mock.patch('validators.validators.socket.getaddrinfo', side_effect=socket.gaierror('no such host'))
    def test_returns_none_for_resolution_error(self, mock_getaddrinfo):
        assert validators.resolve_and_validate_webhook_url('http://example.com') is None


class TestFindScriptPath:
    """Tests for find_script_path (path-confined script resolution)."""

    @pytest.mark.parametrize('script', [
        123,
        None,
        ['Echo.py'],
    ])
    def test_non_string_returns_none(self, script):
        assert validators.find_script_path(script) is None

    def test_non_py_extension_returns_none(self):
        assert validators.find_script_path('Echo.txt') is None

    def test_valid_script_in_spellbookscripts(self):
        path = validators.find_script_path('Echo.py')
        assert path is not None
        assert path.endswith(os.path.join('spellbookscripts', 'Echo.py'))

    def test_valid_nested_script_in_apps(self):
        path = validators.find_script_path('Notary/Notary.py')
        assert path is not None
        assert path.endswith(os.path.join('apps', 'Notary', 'Notary.py'))

    def test_nonexistent_py_file_returns_none(self):
        assert validators.find_script_path('nonexistent.py') is None

    def test_path_traversal_rejected(self):
        assert validators.find_script_path('../../some_other_package/module.py') is None

    def test_valid_script_rejects_traversal_out_of_roots(self):
        assert validators.valid_script('../../transactionfactory.py') is False
        assert validators.valid_script('../transactionfactory.py') is False

    def test_absolute_path_component_returns_none(self):
        assert validators.find_script_path('/etc/passwd.py') is None

    def test_nonexistent_internal_traversal_reports_resolved_outside_roots(self):
        from validators.validators import _resolve_script_path
        path, reason = _resolve_script_path('foo/../nonexistent.py')
        assert path is None
        assert reason == 'resolved_outside_roots'
        assert validators.find_script_path('foo/../nonexistent.py') is None


class TestValidScript:
    """Tests for valid_script's distinct rejection log messages."""

    @mock.patch('validators.validators.LOG')
    def test_invalid_type_logs_message(self, mock_log):
        assert validators.valid_script(123) is False
        mock_log.error.assert_called_once_with('Script 123 is invalid: must be a string ending in .py')

    @mock.patch('validators.validators.LOG')
    def test_invalid_extension_logs_message(self, mock_log):
        assert validators.valid_script('Echo.txt') is False
        mock_log.error.assert_called_once_with('Script Echo.txt is invalid: must be a string ending in .py')

    @mock.patch('validators.validators.LOG')
    def test_not_found_logs_message(self, mock_log):
        assert validators.valid_script('nonexistent.py') is False
        mock_log.error.assert_called_once_with('Script nonexistent.py is invalid: file not found in spellbookscripts or apps directory')

    @mock.patch('validators.validators.LOG')
    def test_traversal_logs_distinct_message(self, mock_log):
        assert validators.valid_script('../transactionfactory.py') is False
        mock_log.error.assert_called_once_with('Script ../transactionfactory.py is invalid: not found in or resolved outside spellbookscripts/apps')
