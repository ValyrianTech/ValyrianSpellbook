#!/usr/bin/env python
from helpers.setupscripthelpers import spellbook_call


print('Starting Spellbook integration test: explorers')
print('----------------------------------------------\n')

# --------------------------------------------------------------------------------------------------------
print('Getting the list of configured explorers')
configured_explorers = spellbook_call('get_explorers')

if configured_explorers:
    print('--> Explorers found at beginning of test, deleting them before continuing')
    for explorer_id in configured_explorers:
        print(f'----> Get explorer config {explorer_id}')
        response = spellbook_call('get_explorer_config', explorer_id)
        print(f'----> Deleting explorer {explorer_id}')
        response = spellbook_call('delete_explorer', explorer_id)
        assert response is None

    print('\nGetting the list of configured explorers, should be empty')
    response = spellbook_call('get_explorers')
    assert isinstance(response, list)
    assert len(response) == 0

print('--------------------------------------------------------------------------------------------------------')
print('Saving Blockchain.info')
response = spellbook_call('save_explorer', 'blockchain.info', 'Blockchain.info', 10)
assert response is None

response = spellbook_call('get_explorer_config', 'blockchain.info')
assert response['priority'] == 10
assert response['url'] is None
assert response['api_key'] == ''
assert response['type'] == 'Blockchain.info'

print('--------------------------------------------------------------------------------------------------------')
print('Saving Blockstream.info')
response = spellbook_call('save_explorer', 'blockstream.info', 'Blockstream.info', 2)
assert response is None

response = spellbook_call('get_explorer_config', 'blockstream.info')
assert response['priority'] == 2
assert response['url'] is None
assert response['api_key'] == ''
assert response['type'] == 'Blockstream.info'

print('--------------------------------------------------------------------------------------------------------')
print('Saving blockexplorer.com')
response = spellbook_call('save_explorer', 'blockexplorer.com', 'Insight', 3, '--url={}'.format("https://blockexplorer.com/api"))
assert response is None

response = spellbook_call('get_explorer_config', 'blockexplorer.com')
assert response['priority'] == 3
assert response['url'] == "https://blockexplorer.com/api"
assert response['api_key'] == ''
assert response['type'] == 'Insight'

print('--------------------------------------------------------------------------------------------------------')
print('Saving chain.so')
chain_so_key = 'ABC123'
response = spellbook_call('save_explorer', 'chain.so', 'Chain.so', 4, f'--explorer_api_key={chain_so_key}')
assert response is None

response = spellbook_call('get_explorer_config', 'chain.so')
assert response['priority'] == 4
assert response['url'] is None
assert response['api_key'] == chain_so_key
assert response['type'] == 'Chain.so'

print('--------------------------------------------------------------------------------------------------------')
print('Getting the list of configured explorers')
response = spellbook_call('get_explorers')
assert response == ['blockstream.info', 'blockexplorer.com', 'chain.so', 'blockchain.info']

print('--------------------------------------------------------------------------------------------------------')
print('Updating Blockchain.info with priority 1')
response = spellbook_call('save_explorer', 'blockchain.info', 'Blockchain.info', 1)
assert response is None

response = spellbook_call('get_explorers')
assert response == ['blockchain.info', 'blockstream.info', 'blockexplorer.com', 'chain.so']